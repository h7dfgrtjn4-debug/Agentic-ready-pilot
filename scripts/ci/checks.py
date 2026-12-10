#!/usr/bin/env python3
"""Repository checks for the agentic-ready pilot. Python stdlib only.

Usage:
  python3 scripts/ci/checks.py all --base <ref> [--root <path>]
  python3 scripts/ci/checks.py <check> [--base <ref>] [--root <path>]

Exit code 1 if any check FAILs. Results also go to $GITHUB_STEP_SUMMARY.
In CI this file is loaded from the base commit (checker_from_base), so a pull
request cannot weaken the checks that judge it.
"""
import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata

AGENTS = "AGENTS.md"
SIZE_BUDGET = 6144
LINKS = ("CLAUDE.md", ".github/copilot-instructions.md")
SKILL_RE = re.compile(r"`skill:([a-z0-9][a-z0-9-]*)`")
EVIDENCE = "evidence"
FOLDER_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)
MANIFEST = "MANIFEST.sha256"
REPORTS = "docs/reports"
VERDICTS = ("PASS", "PASS WITH FOLLOW-UPS", "REVISE", "BLOCKED", "STALE")
HEADER_KEYS = ("verdict", "verified_sha", "verified_at", "verify_cmd")
STALE_DAYS = 30
WORKFLOW = ".github/workflows/ci.yml"
BASE_MARKERS = ('git show "$BASE:scripts/ci/checks.py"', "base_checks.py all")
PROTECTED = ("scripts/ci/", ".github/")
SHA40 = re.compile(r"^[0-9a-f]{40}$")
SECRET_PATTERNS = {
    "aws-access-key": r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    "github-token": r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b",
    "github-pat": r"\bgithub_pat_[A-Za-z0-9_]{60,}\b",
    "slack-token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b",
    "google-api-key": r"\bAIza[0-9A-Za-z_-]{35}\b",
    "openai-key": r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}\b",
    "anthropic-key": r"\bsk-ant-[A-Za-z0-9_-]{32,}\b",
    "private-key": r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----",
}


class Result:
    def __init__(self, name, status, lines=()):
        self.name, self.status, self.lines = name, status, list(lines)


def git(root, *args, check=True):
    p = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p


def merge_base(root, base):
    if not base:
        raise RuntimeError("--base is required for this check")
    return git(root, "merge-base", base, "HEAD").stdout.strip()


def changed(root, base, filt, *paths):
    """Name-status of changes from merge-base(base, HEAD) to the working tree.
    Renames are reported as D + A so a rename can never hide behind a filter."""
    mb = merge_base(root, base)
    args = ["diff", "--name-status", "--no-renames", "-z"]
    if filt:
        args.append(f"--diff-filter={filt}")
    out = git(root, *args, mb, "--", *paths).stdout
    parts = [x for x in out.split("\0") if x]
    return [[parts[i], parts[i + 1]] for i in range(0, len(parts) - 1, 2)]


def read(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return f.read()


# 1
def symlinks_ok(root, base):
    target = os.path.realpath(os.path.join(root, AGENTS))
    bad = []
    for rel in LINKS:
        p = os.path.join(root, rel)
        if not os.path.islink(p):
            bad.append(f"{rel} is not a symlink")
        elif os.path.realpath(p) != target:
            bad.append(f"{rel} does not resolve to {AGENTS}")
    if not os.path.isfile(target):
        bad.append(f"{AGENTS} missing")
    return Result("symlinks_ok", "FAIL" if bad else "OK", bad or ["2/2 symlinks resolve to AGENTS.md"])


# 2
def size_budget(root, base):
    p = os.path.join(root, AGENTS)
    if not os.path.isfile(p):
        return Result("size_budget", "FAIL", [f"{AGENTS} missing"])
    n = os.path.getsize(p)
    ok = n <= SIZE_BUDGET
    return Result("size_budget", "OK" if ok else "FAIL", [f"{AGENTS} = {n} B (budget {SIZE_BUDGET})"])


# 3
def no_phantom_skills(root, base):
    names = sorted(set(SKILL_RE.findall(read(root, AGENTS))))
    missing = [n for n in names
               if not os.path.isfile(os.path.join(root, ".agents/skills", n, "SKILL.md"))]
    if missing:
        return Result("no_phantom_skills", "FAIL",
                      [f"skill:{n} has no .agents/skills/{n}/SKILL.md" for n in missing])
    return Result("no_phantom_skills", "OK", [f"{len(names)} skill(s) referenced, all present"])


# 4
def evidence_symlinks(root):
    staged = git(root, "ls-files", "-s", "-z", "--", f"{EVIDENCE}/").stdout.split("\0")
    links = {e.split("\t", 1)[1] for e in staged if e.startswith("120000 ")}
    for d, dirs, files in os.walk(os.path.join(root, EVIDENCE)):
        for n in dirs + files:
            if os.path.islink(os.path.join(d, n)):
                links.add(os.path.relpath(os.path.join(d, n), root))
    return sorted(links)


def fold(name):
    return unicodedata.normalize("NFC", name).casefold()


def evidence_append_only(root, base):
    mb = merge_base(root, base)
    on_base = git(root, "ls-tree", "-d", "--name-only", "-z", f"{mb}", f"{EVIDENCE}/",
                  check=False).stdout.split("\0")
    base_folders = {p.split("/", 1)[1] for p in on_base if p.startswith(f"{EVIDENCE}/")}
    base_folded = {fold(n): n for n in base_folders}
    bad, new_folders = [], set()
    for status, path in changed(root, base, None, f"{EVIDENCE}/"):
        if status != "A":
            bad.append(f"{status} {path} (existing evidence may only be added to, never changed)")
            continue
        parts = path.split("/")
        if len(parts) < 3:
            bad.append(f"A {path} (evidence files belong in evidence/<YYYY-MM-DD>-<slug>/)")
        elif parts[1] in base_folders:
            bad.append(f"A {path} (adds to existing folder {parts[1]}; add a new folder instead)")
        else:
            new_folders.add(parts[1])
    for name in sorted(new_folders):
        if not FOLDER_RE.fullmatch(name) or parse_date(name[:10]) is None:
            bad.append(f"new folder evidence/{name}/ must be named YYYY-MM-DD-<lowercase-slug>")
        if fold(name) in base_folded:
            bad.append(f"new folder evidence/{name}/ collides with existing "
                       f"evidence/{base_folded[fold(name)]}/ on case-insensitive disks")
    bad += [f"symlink {p} (symlinks are not allowed under evidence/)" for p in evidence_symlinks(root)]
    tops = {p.split("/", 1)[0] for p in
            git(root, "ls-files", "-co", "--exclude-standard", "-z").stdout.split("\0") if "/" in p}
    bad += [f"{t}/ shadows {EVIDENCE}/ on case-insensitive disks" for t in sorted(tops)
            if fold(t) == fold(EVIDENCE) and t != EVIDENCE]
    if bad:
        return Result("evidence_append_only", "FAIL", bad)
    return Result("evidence_append_only", "OK", ["only new evidence folders added; no symlinks"])


def manifests(root):
    found = []
    for d, _dirs, files in os.walk(os.path.join(root, EVIDENCE)):
        if MANIFEST in files:
            found.append(os.path.join(d, MANIFEST))
    return sorted(found)


def evidence_folders(root):
    base = os.path.join(root, EVIDENCE)
    if not os.path.isdir(base):
        return []
    return sorted(os.path.join(base, n) for n in os.listdir(base)
                  if os.path.isdir(os.path.join(base, n)) and not os.path.islink(os.path.join(base, n)))


def hash_nofollow(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def parse_manifest(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            s = line.rstrip("\n")
            if not s.strip() or s.lstrip().startswith("#"):
                continue
            m = re.match(r"^([0-9a-fA-F]{64}) [ *](.+)$", s)
            out.append((n, m.group(1).lower(), m.group(2)) if m else (n, None, s))
    return out


def is_absolute(p):
    return p.startswith("/") or bool(re.match(r"^[A-Za-z]:[\\/]", p))


# 5
def manifest_ok(root, base):
    bad, count = [], 0
    for folder in evidence_folders(root):
        if not os.path.isfile(os.path.join(folder, MANIFEST)):
            bad.append(f"{os.path.relpath(folder, root)}/ has no {MANIFEST}")
    for mpath in manifests(root):
        folder = os.path.dirname(mpath)
        rel_m = os.path.relpath(mpath, root)
        entries = parse_manifest(mpath)
        if not entries:
            bad.append(f"{rel_m} lists no files")
        seen = set()
        for n, digest, p in entries:
            if digest is None:
                bad.append(f"{rel_m}:{n} unparseable line")
                continue
            if is_absolute(p):
                target = os.path.join(folder, os.path.basename(p))  # legacy absolute
            else:
                target = os.path.normpath(os.path.join(folder, p))
                if not target.startswith(folder + os.sep):
                    bad.append(f"{rel_m}:{n} path escapes its folder: {p}")
                    continue
            if target in seen:
                bad.append(f"{rel_m}:{n} duplicate entry: {p}")
                continue
            seen.add(target)
            if os.path.islink(target):
                bad.append(f"{rel_m}:{n} listed file is a symlink: {p}")
                continue
            if not os.path.isfile(target):
                bad.append(f"{rel_m}:{n} listed file missing: {p}")
                continue
            if hash_nofollow(target) != digest:
                bad.append(f"{rel_m}:{n} hash mismatch: {p}")
                continue
            count += 1
    if bad:
        return Result("manifest_ok", "FAIL", bad)
    return Result("manifest_ok", "OK", [f"{len(manifests(root))} manifest(s), {count} file hash(es) match"])


# 6 (rules for manifests that are new in this change; manifests already on base are legacy)
def manifest_relative(root, base):
    mb = merge_base(root, base)
    bad, new = [], 0
    for mpath in manifests(root):
        rel_m = os.path.relpath(mpath, root)
        if git(root, "cat-file", "-e", f"{mb}:{rel_m}", check=False).returncode == 0:
            continue  # present on base: legacy format allowed
        new += 1
        folder = os.path.dirname(mpath)
        listed = set()
        for n, digest, p in parse_manifest(mpath):
            if digest is None:
                continue  # reported by manifest_ok
            if is_absolute(p) or ".." in p.replace("\\", "/").split("/"):
                bad.append(f"{rel_m}:{n} new manifest must use a relative path inside its folder: {p}")
            else:
                listed.add(os.path.normpath(os.path.join(folder, p)))
        for d, _dirs, files in os.walk(folder):
            for f in files:
                full = os.path.join(d, f)
                if full != mpath and full not in listed:
                    bad.append(f"{rel_m} does not list {os.path.relpath(full, root)}")
    if bad:
        return Result("manifest_relative", "FAIL", bad)
    return Result("manifest_relative", "OK", [f"{new} new manifest(s): relative paths, every file listed"])


# 7 (static text check: it cannot stop a PR that rewrites ci.yml; see AGENTS.md gate rule 5)
def checker_from_base(root, base):
    p = os.path.join(root, WORKFLOW)
    text = read(root, WORKFLOW) if os.path.isfile(p) else ""
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    lines = [f"{WORKFLOW} has no non-comment line containing `{m}`" for m in BASE_MARKERS if m not in code]
    direct = [line.strip() for line in code.splitlines()
              if re.search(r"python3?\s+\.?/?scripts/ci/checks\.py", line)]
    lines += [f"{WORKFLOW} runs the PR's own checker: {d}" for d in direct]
    failed = bool(lines)
    if base and not failed:
        touched = [r[1] for r in changed(root, base, None, *PROTECTED)]
        if touched:
            lines.append("NOTICE protected paths changed (Owner must approve explicitly): "
                         + ", ".join(sorted(set(touched))))
    if failed:
        return Result("checker_from_base", "FAIL", lines)
    return Result("checker_from_base", "OK",
                  ["workflow text loads the checker from the base commit "
                   "(static check; a PR that rewrites ci.yml needs Owner review)"] + lines)


def report_files(root):
    return sorted(p for p in glob.glob(os.path.join(root, REPORTS, "*.md"))
                  if os.path.basename(p).lower() != "readme.md")


def header(path):
    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    out = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return out
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return None


def parse_date(s):
    try:
        return dt.date.fromisoformat(s[:10])
    except ValueError:
        return None


# 8
def verdict_header(root, base):
    bad = []
    files = report_files(root)
    for p in files:
        rel = os.path.relpath(p, root)
        h = header(p)
        if h is None:
            bad.append(f"{rel}: no front-matter header")
            continue
        for k in HEADER_KEYS:
            if not h.get(k):
                bad.append(f"{rel}: missing {k}")
        if h.get("verdict") and h["verdict"] not in VERDICTS:
            bad.append(f"{rel}: verdict '{h['verdict']}' not in {', '.join(VERDICTS)}")
        if h.get("verified_sha") and not SHA40.match(h["verified_sha"]):
            bad.append(f"{rel}: verified_sha must be a full 40-char SHA")
        if h.get("verified_at") and parse_date(h["verified_at"]) is None:
            bad.append(f"{rel}: verified_at is not an ISO date")
    if bad:
        return Result("verdict_header", "FAIL", bad)
    return Result("verdict_header", "OK", [f"{len(files)} report(s) with a complete header"])


def valid_reports(root):
    for p in report_files(root):
        h = header(p)
        if h and all(h.get(k) for k in HEADER_KEYS):
            yield os.path.relpath(p, root), h


# 9 (lists, never fails: age alone is not proof of a wrong result)
def stale_flag(root, base, today=None):
    today = today or dt.date.today()
    stale = []
    for rel, h in valid_reports(root):
        d = parse_date(h["verified_at"])
        if d and (today - d).days > STALE_DAYS and h["verdict"] != "STALE":
            stale.append(f"STALE {rel}: verified {d.isoformat()} ({(today - d).days} days ago)")
    return Result("stale_flag", "OK", stale or ["no report older than 30 days"])


# 10 (lists, never fails: squash merges drop verified SHAs from history)
def stale_sha(root, base):
    stale = []
    for rel, h in valid_reports(root):
        sha = h["verified_sha"]
        if not SHA40.match(sha) or h["verdict"] == "STALE":
            continue
        r = git(root, "merge-base", "--is-ancestor", sha, "HEAD", check=False)
        if r.returncode != 0:
            stale.append(f"STALE {rel}: verified_sha {sha[:12]} is not in the history of HEAD")
    return Result("stale_sha", "OK", stale or ["every verified_sha is an ancestor of HEAD"])


# 11
def gh_yaml_files(root):
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x != ".git"]
        rel_d = os.path.relpath(d, root)
        for f in files:
            if not f.endswith((".yml", ".yaml")):
                continue
            if f in ("action.yml", "action.yaml") or rel_d == os.path.join(".github", "workflows"):
                out.append(os.path.join(d, f))
    return sorted(out)


USES_RE = re.compile(r"""(?:^\s*(?:-\s*)?|[{,]\s*)["']?uses["']?\s*:\s*["']?([^\s'"#,}]+)""")


ESCAPED_KEY_RE = re.compile(r'"[^"]*\\[^"]*"\s*:')
BLOCK_RE = re.compile(r":\s*[|>][0-9+-]*\s*(?:#.*)?$")
KEY_COL_RE = re.compile(r"^\s*(?:-\s+)*")
ODD_KEY_RE = re.compile(r"^\s*(?:-\s+)*(?:\?\s|!!|&\w|\*\w|<<\s*:)")


def pins_sha(root, base):
    bad, n = [], 0
    for p in gh_yaml_files(root):
        rel = os.path.relpath(p, root)
        with open(p, "rb") as f:
            if f.read(3) == b"\xef\xbb\xbf":
                bad.append(f"{rel}:1 starts with a UTF-8 byte-order mark (some parsers skip the file)")
        block_col = None  # inside a | or > block scalar: lines indented past the key are text
        for i, line in enumerate(read(root, rel).lstrip("\ufeff").splitlines(), 1):
            indent = len(line) - len(line.lstrip())
            if block_col is not None:
                if not line.strip() or indent > block_col:
                    continue
                block_col = None
            code = line.split(" #", 1)[0] if not line.lstrip().startswith("#") else ""
            if ESCAPED_KEY_RE.search(code):
                bad.append(f"{rel}:{i} escaped YAML key (hides what the key is): {code.strip()}")
            if ODD_KEY_RE.match(code):
                bad.append(f"{rel}:{i} anchor, alias, tag or complex key in a workflow key position: {code.strip()}")
            for ref in USES_RE.findall(code):
                n += 1
                if ref.startswith("./"):
                    continue
                if ref.startswith("docker://"):
                    if "@sha256:" not in ref:
                        bad.append(f"{rel}:{i} docker image not pinned by digest: {ref}")
                    continue
                if "@" not in ref or not SHA40.match(ref.rsplit("@", 1)[1]):
                    bad.append(f"{rel}:{i} not pinned to a 40-char SHA: {ref}")
            if BLOCK_RE.search(code):
                block_col = KEY_COL_RE.match(line).end()  # YAML ends the scalar at the key's column
    if bad:
        return Result("pins_sha", "FAIL", bad)
    return Result("pins_sha", "OK", [f"{n} uses: reference(s), all pinned"])


# 12
def zizmor_clean(root, base):
    exe = shutil.which("zizmor")
    if not exe:
        status = "FAIL" if os.environ.get("CI") else "SKIP"
        return Result("zizmor_clean", status, ["zizmor not installed"])
    # --no-config / --no-ignores: a PR cannot silence findings with zizmor.yml or
    # inline ignore comments. --collect=all: workflows, composite actions and
    # dependabot files, even if .gitignore lists them.
    # --strict-collection: a file zizmor cannot parse fails the run instead of being
    # skipped with a warning (round-4 B2: a UTF-8 BOM made zizmor skip a workflow).
    p = subprocess.run([exe, "--offline", "--no-config", "--no-ignores", "--collect=all",
                        "--strict-collection", "--format", "json", "."],
                       cwd=root, capture_output=True, text=True)
    # zizmor exits 0 (no findings) or 10-14 (findings by max severity). Anything else,
    # or output that is not a JSON list, means no audit happened: a crash is a FAIL.
    if p.returncode not in (0, 10, 11, 12, 13, 14):
        return Result("zizmor_clean", "FAIL",
                      [f"zizmor exited {p.returncode}: no audit was performed",
                       *[line for line in p.stderr.strip().splitlines() if "INFO" not in line][-5:]])
    try:
        findings = json.loads(p.stdout)
        if not isinstance(findings, list):
            raise ValueError("not a list")
    except ValueError:
        return Result("zizmor_clean", "FAIL", ["zizmor output is not a JSON list", p.stderr.strip()[-500:]])
    high = [f for f in findings
            if str(f.get("determinations", {}).get("severity", "")).lower() == "high"]
    lines = [f"{f.get('ident')}: {f.get('desc')}" for f in high]
    others = len(findings) - len(high)
    if high:
        return Result("zizmor_clean", "FAIL", lines)
    return Result("zizmor_clean", "OK", [f"0 high finding(s); {others} lower"])


# 13
def secret_scan(root, base):
    files = git(root, "ls-files", "-co", "--exclude-standard").stdout.splitlines()
    pats = {k: re.compile(v) for k, v in SECRET_PATTERNS.items()}
    hits = []
    for rel in files:
        p = os.path.join(root, rel)
        if not os.path.isfile(p) or os.path.islink(p) or os.path.getsize(p) > 1_000_000:
            continue
        with open(p, "rb") as f:
            data = f.read()
        if b"\0" in data:
            continue
        text = data.decode("utf-8", "replace")
        for i, line in enumerate(text.splitlines(), 1):
            for k, rx in pats.items():
                if rx.search(line):
                    hits.append(f"{rel}:{i} looks like {k}")
    if hits:
        return Result("secret_scan", "FAIL", hits)
    return Result("secret_scan", "OK", [f"{len(files)} file(s) scanned, no secret pattern"])


CHECKS = {f.__name__: f for f in (
    symlinks_ok, size_budget, no_phantom_skills, evidence_append_only, manifest_ok,
    manifest_relative, checker_from_base, verdict_header, stale_flag, stale_sha,
    pins_sha, zizmor_clean, secret_scan)}


def run(names, root, base):
    results = []
    for name in names:
        try:
            results.append(CHECKS[name](root, base))
        except Exception as e:  # a crashing check is a failing check
            results.append(Result(name, "FAIL", [f"error: {e}"]))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("check", choices=["all", *CHECKS])
    ap.add_argument("--base")
    ap.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    if a.check == "all" and not a.base:
        ap.error("all requires --base")
    names = list(CHECKS) if a.check == "all" else [a.check]
    results = run(names, root, a.base)
    out = []
    for r in results:
        out.append(f"[{r.status}] {r.name}")
        out += [f"    {line}" for line in r.lines]
    fails = sum(r.status == "FAIL" for r in results)
    out.append(f"{len(results) - fails}/{len(results)} not failing" + (f", {fails} FAIL" if fails else ""))
    text = "\n".join(out)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("```\n" + text + "\n```\n")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
