#!/usr/bin/env python3
"""Measure the pilot key results (PRD §6) from the repository itself.

Usage:
  python3 scripts/kr_report.py --since <pilot-start-ref> [--false-positives N] [--strict]

KR1 checks present in scripts/ci/checks.py            target 13
KR2 checks with a red AND a green test (static scan)  target 13
KR3 merges logged with red CI or without PASS         target 0
KR4 existing evidence files changed since --since     target 0
KR5 false positives (GitHub issues, passed in)        target <= 2
KR6 merges logged green + PASS                        target >= 6
KR7 extra cost                                        manual

--strict exits 1 when a stop rule is hit (KR3 > 0, KR4 > 0, or an invalid
merge log), for the weekly audit in AGENTS.md gate rule 4.
Reads only local files and git. Python stdlib only.
"""
import argparse
import ast
import glob
import importlib.util
import os
import re
import subprocess
import sys

TARGETS = {"KR1": 13, "KR2": 13, "KR3": 0, "KR4": 0, "KR5": 2, "KR6": 6}
MERGE_DIR_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-merge-pr(\d+)$")
MERGE_KEYS = ("pr", "head_sha", "ci_run", "ci_status", "verdict", "verdict_report",
              "merged_sha", "merged_at", "merged_by")
PASSING = ("PASS", "PASS WITH FOLLOW-UPS")
SHA40 = re.compile(r"^[0-9a-f]{40}$")


def git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=True).stdout


def load_checks(root):
    path = os.path.join(root, "scripts", "ci", "checks.py")
    spec = importlib.util.spec_from_file_location("pilot_checks", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.CHECKS)


def proven_checks(root, names):
    """Static scan of tests/: which checks have a red test and a green test."""
    red, green = set(), set()
    for path in sorted(glob.glob(os.path.join(root, "tests", "test_*.py"))):
        with open(path, encoding="utf-8") as f:
            src = f.read()
        for node in ast.walk(ast.parse(src)):
            if not (isinstance(node, ast.FunctionDef) and node.name.startswith("test_")):
                continue
            body = ast.get_source_segment(src, node) or ""
            used = set(re.findall(r'run_check\("(\w+)"\)', body))
            used |= set(re.findall(r"checks\.(\w+)\(", body))
            used &= set(names)
            if not used:
                continue
            if "assertRed(" in body or 'startswith("STALE' in body and "assertTrue(" in body:
                red |= used
            if ("assertGreen(" in body or '.status, "OK")' in body
                    or 'assertFalse(any(line.startswith("STALE")' in body):
                green |= used
    return sorted(n for n in names if n in red and n in green), red, green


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


def merge_logs(root):
    logs, invalid = [], []
    for d in sorted(glob.glob(os.path.join(root, "evidence", "*-merge-pr*"))):
        name = os.path.basename(d)
        m = MERGE_DIR_RE.match(name)
        rel = os.path.relpath(os.path.join(d, "merge.md"), root)
        if not m or not os.path.isfile(os.path.join(d, "merge.md")):
            invalid.append(f"{name}: expected evidence/<YYYY-MM-DD>-merge-pr<N>/merge.md")
            continue
        h = header(os.path.join(d, "merge.md"))
        missing = [k for k in MERGE_KEYS if not (h or {}).get(k)]
        if missing:
            invalid.append(f"{rel}: missing {', '.join(missing)}")
            continue
        problems = []
        if h["pr"] != m.group(1):
            problems.append(f"pr {h['pr']} does not match folder pr{m.group(1)}")
        for k in ("head_sha", "merged_sha"):
            if not SHA40.match(h[k]):
                problems.append(f"{k} is not a 40-char SHA")
        if problems:
            invalid.append(f"{rel}: " + "; ".join(problems))
            continue
        h["_path"] = rel
        logs.append(h)
    return logs, invalid


def evidence_changes(root, since):
    """Every commit since the pilot start, merges included (-m, against each parent):
    any evidence path that was modified, deleted, renamed or type-changed. Net diffs
    are not enough: a file added during the pilot and edited later nets out as 'A'."""
    out = git(root, "log", "-m", "--no-renames", "--name-status", "-z", "--format=%x00%H",
              f"{since}..HEAD", "--", "evidence/")
    found, commit, tokens = {}, None, [t for t in out.split("\0") if t != ""]
    i = 0
    while i < len(tokens):
        t = tokens[i].strip("\n")
        if re.fullmatch(r"[0-9a-f]{40}", t):
            commit, i = t, i + 1
            continue
        status, path = t, tokens[i + 1] if i + 1 < len(tokens) else ""
        i += 2
        if status != "A":
            commits = found.setdefault(f"{status} {path}", [])
            short = commit[:12] if commit else "?"
            if short not in commits:
                commits.append(short)
    return [f"{k} (commit {', '.join(v)})" for k, v in found.items()]


def report(root, since, false_positives=None):
    names = load_checks(root)
    proven, _red, _green = proven_checks(root, names)
    logs, invalid = merge_logs(root)
    red_merges = [h for h in logs if h["ci_status"].lower() != "green" or h["verdict"] not in PASSING]
    good_merges = [h for h in logs if h not in red_merges]
    changes = evidence_changes(root, since)
    rows = [
        ("KR1", "checks present", len(names), f"{TARGETS['KR1']}", len(names) >= TARGETS["KR1"]),
        ("KR2", "checks with red + green test", len(proven), f"{TARGETS['KR2']}", len(proven) >= TARGETS["KR2"]),
        ("KR3", "merges on red CI / without PASS", len(red_merges), "0", not red_merges),
        ("KR4", "existing evidence changed", len(changes), "0", not changes),
        ("KR5", "false positives", "n/a" if false_positives is None else false_positives, "≤ 2",
         None if false_positives is None else false_positives <= TARGETS["KR5"]),
        ("KR6", "merges green + PASS", len(good_merges), "≥ 6", len(good_merges) >= TARGETS["KR6"]),
        ("KR7", "extra cost", "manual", "฿0", None),
    ]
    lines = [f"# Pilot KR report — HEAD {git(root, 'rev-parse', 'HEAD').strip()[:12]}, since {since}", "",
             "| KR | Measure | Value | Target | Status |", "|---|---|---|---|---|"]
    for kr, what, val, tgt, ok in rows:
        status = "—" if ok is None else ("met" if ok else "not met")
        lines.append(f"| {kr} | {what} | {val} | {tgt} | {status} |")
    unproven = [n for n in names if n not in proven]
    if unproven:
        lines += ["", "KR2 not yet proven: " + ", ".join(unproven)]
    for h in red_merges:
        lines.append(f"KR3 red merge: PR {h['pr']} ci_status={h['ci_status']} verdict={h['verdict']} ({h['_path']})")
    lines += [f"KR4 change: {c}" for c in changes]
    lines += [f"invalid merge log: {i}" for i in invalid]
    stop = bool(red_merges or changes or invalid)
    lines += ["", "STOP RULE HIT" if stop else "no stop rule hit"]
    return "\n".join(lines), stop


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True, help="pilot start ref (evidence baseline)")
    ap.add_argument("--false-positives", type=int)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    text, stop = report(os.path.abspath(a.root), a.since, a.false_positives)
    print(text)
    return 1 if (a.strict and stop) else 0


if __name__ == "__main__":
    sys.exit(main())
