"""Every check is shown RED on a known-bad input and GREEN on a good one.

Each test builds a throwaway git repo from this repo's files, commits it as
the base, then changes it the way a pull request would.
"""
import datetime as dt
import glob
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, "scripts", "ci", "checks.py")
spec = importlib.util.spec_from_file_location("checks", CHECKER)
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)

COPY = ["AGENTS.md", "CLAUDE.md", ".agents", ".claude", ".github", "docs", "scripts"]


def sh(cwd, *cmd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def sha256(path):
    import hashlib
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Repo(unittest.TestCase):
    """Fixture: this repo's files + one evidence folder, committed as base."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.r = os.path.join(self.tmp, "repo")
        os.mkdir(self.r)
        for name in COPY:
            src = os.path.join(ROOT, name)
            dst = os.path.join(self.r, name)
            if os.path.islink(src):
                os.symlink(os.readlink(src), dst)
            elif os.path.isdir(src):
                shutil.copytree(src, dst, symlinks=True,
                                ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy2(src, dst)
        # the fixture must not inherit this repo's real reports (their SHAs are not in its history)
        for rep in glob.glob(os.path.join(self.r, "docs", "reports", "*.md")):
            if os.path.basename(rep).lower() != "readme.md":
                os.remove(rep)
        self.ev = os.path.join(self.r, "evidence", "2026-01-01-base")
        os.makedirs(self.ev)
        self.write("evidence/2026-01-01-base/a.txt", "alpha\n")
        self.write("evidence/2026-01-01-base/b.txt", "beta\n")
        self.manifest("evidence/2026-01-01-base", ["a.txt", "b.txt"])
        sh(self.r, "git", "init", "-q", "-b", "main")
        sh(self.r, "git", "config", "user.email", "t@example.invalid")
        sh(self.r, "git", "config", "user.name", "test")
        self.commit("base")
        self.base = sh(self.r, "git", "rev-parse", "HEAD")
        sh(self.r, "git", "checkout", "-q", "-b", "pr")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    # helpers
    def path(self, rel):
        return os.path.join(self.r, rel)

    def write(self, rel, text):
        p = self.path(rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    def manifest(self, folder, names, absolute_prefix=None):
        lines = []
        for n in names:
            shown = f"{absolute_prefix}/{n}" if absolute_prefix else n
            lines.append(f"{sha256(self.path(f'{folder}/{n}'))}  {shown}\n")
        self.write(f"{folder}/MANIFEST.sha256", "".join(lines))

    def commit(self, msg):
        sh(self.r, "git", "add", "-A")
        sh(self.r, "git", "commit", "-q", "-m", msg)

    def run_check(self, name):
        return checks.CHECKS[name](self.r, self.base)

    def assertGreen(self, res):
        self.assertIn(res.status, ("OK", "SKIP"), "\n".join(res.lines))

    def assertRed(self, res, because=None):
        self.assertEqual(res.status, "FAIL", "\n".join(res.lines))
        if because:
            self.assertTrue(any(because in line for line in res.lines),
                            f"red, but not because of {because!r}: {res.lines}")

    def report(self, rel, verdict="PASS", sha=None, date=None, cmd="python3 scripts/ci/checks.py all"):
        sha = sha or self.base
        date = date or dt.date.today().isoformat()
        self.write(rel, f"---\nverdict: {verdict}\nverified_sha: {sha}\n"
                        f"verified_at: {date}\nverify_cmd: {cmd}\n---\n\nBody.\n")


class TestInstructionFile(Repo):
    def test_symlinks_green(self):
        self.assertGreen(self.run_check("symlinks_ok"))

    def test_symlinks_red_when_copied(self):
        os.remove(self.path("CLAUDE.md"))
        shutil.copy2(self.path("AGENTS.md"), self.path("CLAUDE.md"))
        self.assertRed(self.run_check("symlinks_ok"))

    def test_symlinks_red_when_pointing_elsewhere(self):
        self.write("OTHER.md", "x\n")
        os.remove(self.path(".github/copilot-instructions.md"))
        os.symlink("../OTHER.md", self.path(".github/copilot-instructions.md"))
        self.assertRed(self.run_check("symlinks_ok"))

    def test_size_green(self):
        self.assertGreen(self.run_check("size_budget"))

    def test_size_red_at_7kb(self):
        with open(self.path("AGENTS.md"), "a", encoding="utf-8") as f:
            f.write("x" * 7 * 1024)
        self.assertRed(self.run_check("size_budget"))

    def test_phantom_green(self):
        self.assertGreen(self.run_check("no_phantom_skills"))

    def test_phantom_red(self):
        with open(self.path("AGENTS.md"), "a", encoding="utf-8") as f:
            f.write("\nAlso use `skill:does-not-exist`.\n")
        self.assertRed(self.run_check("no_phantom_skills"))


class TestEvidence(Repo):
    def test_append_green_new_folder(self):
        self.write("evidence/2026-02-01-new/log.txt", "ok\n")
        self.manifest("evidence/2026-02-01-new", ["log.txt"])
        self.commit("add evidence")
        self.assertGreen(self.run_check("evidence_append_only"))

    def test_append_red_modify(self):
        self.write("evidence/2026-01-01-base/a.txt", "changed\n")
        self.commit("edit")
        self.assertRed(self.run_check("evidence_append_only"))

    def test_append_red_modify_uncommitted(self):
        self.write("evidence/2026-01-01-base/a.txt", "changed\n")
        self.assertRed(self.run_check("evidence_append_only"))

    def test_append_red_delete(self):
        os.remove(self.path("evidence/2026-01-01-base/b.txt"))
        self.commit("delete")
        self.assertRed(self.run_check("evidence_append_only"))

    def test_append_red_rename(self):
        sh(self.r, "git", "mv", "evidence/2026-01-01-base/a.txt", "evidence/2026-01-01-base/z.txt")
        self.commit("rename")
        self.assertRed(self.run_check("evidence_append_only"))

    def test_append_green_when_main_moved_ahead(self):
        # main gains new evidence after the PR branched; the PR itself is clean
        sh(self.r, "git", "checkout", "-q", "main")
        self.write("evidence/2026-03-01-main/m.txt", "m\n")
        self.manifest("evidence/2026-03-01-main", ["m.txt"])
        self.commit("main evidence")
        sh(self.r, "git", "checkout", "-q", "pr")
        self.write("docs/note.md", "doc only\n")
        self.commit("docs")
        res = checks.CHECKS["evidence_append_only"](self.r, "main")
        self.assertGreen(res)

    def test_manifest_green(self):
        self.assertGreen(self.run_check("manifest_ok"))

    def test_manifest_red_one_byte(self):
        with open(self.path("evidence/2026-01-01-base/a.txt"), "a") as f:
            f.write("!")
        self.assertRed(self.run_check("manifest_ok"))

    def test_manifest_red_missing_file(self):
        os.remove(self.path("evidence/2026-01-01-base/a.txt"))
        self.assertRed(self.run_check("manifest_ok"))

    def test_manifest_red_path_escape(self):
        self.write("evidence/2026-02-02-x/MANIFEST.sha256",
                   f"{sha256(self.path('AGENTS.md'))}  ../../AGENTS.md\n")
        self.assertRed(self.run_check("manifest_ok"))

    def test_manifest_green_legacy_absolute_by_basename(self):
        self.manifest("evidence/2026-01-01-base", ["a.txt", "b.txt"],
                      absolute_prefix="/Users/someone/ai-office/evidence/2026-01-01-base")
        self.assertGreen(self.run_check("manifest_ok"))

    def test_relative_green_new_relative(self):
        self.write("evidence/2026-02-01-new/log.txt", "ok\n")
        self.manifest("evidence/2026-02-01-new", ["log.txt"])
        self.assertGreen(self.run_check("manifest_relative"))

    def test_relative_red_new_absolute(self):
        self.write("evidence/2026-02-01-new/log.txt", "ok\n")
        self.manifest("evidence/2026-02-01-new", ["log.txt"], absolute_prefix="/tmp/x")
        self.assertRed(self.run_check("manifest_relative"))

    def test_relative_green_legacy_absolute_on_base(self):
        sh(self.r, "git", "checkout", "-q", "main")
        self.write("evidence/2025-12-01-legacy/l.txt", "legacy\n")
        self.manifest("evidence/2025-12-01-legacy", ["l.txt"], absolute_prefix="/Users/x")
        self.commit("legacy evidence on base")
        self.base = sh(self.r, "git", "rev-parse", "HEAD")
        sh(self.r, "git", "checkout", "-q", "-B", "pr")
        self.assertGreen(self.run_check("manifest_relative"))
        self.assertGreen(self.run_check("manifest_ok"))


class TestCheckerFromBase(Repo):
    def test_workflow_green(self):
        self.assertGreen(self.run_check("checker_from_base"))

    def test_workflow_red_without_base_checker(self):
        wf = self.path(".github/workflows/ci.yml")
        with open(wf, encoding="utf-8") as f:
            text = f.read()
        text = text.replace('git show "$BASE:scripts/ci/checks.py"', "cat scripts/ci/checks.py")
        with open(wf, "w", encoding="utf-8") as f:
            f.write(text)
        self.assertRed(self.run_check("checker_from_base"))

    def test_notice_on_protected_path_change(self):
        with open(self.path("scripts/ci/checks.py"), "a") as f:
            f.write("\n# tweak\n")
        self.commit("touch checker")
        res = self.run_check("checker_from_base")
        self.assertGreen(res)
        self.assertTrue(any("protected paths changed" in line for line in res.lines))

    def test_pr_cannot_neuter_the_checker(self):
        """A PR replaces the checker with a no-op AND edits evidence.
        Its own checker says OK; the base checker (what CI runs) says FAIL."""
        self.write("scripts/ci/checks.py", "import sys\nsys.exit(0)\n")
        self.write("evidence/2026-01-01-base/a.txt", "tampered\n")
        self.commit("sneaky")
        own = subprocess.run([sys.executable, "scripts/ci/checks.py", "all", "--base", self.base],
                             cwd=self.r, capture_output=True, text=True)
        self.assertEqual(own.returncode, 0)  # the PR's checker lies
        base_checker = os.path.join(self.tmp, "base_checks.py")
        with open(base_checker, "w", encoding="utf-8") as f:
            f.write(sh(self.r, "git", "show", f"{self.base}:scripts/ci/checks.py"))
        ci = subprocess.run([sys.executable, base_checker, "all", "--base", self.base],
                            cwd=self.r, capture_output=True, text=True)
        self.assertEqual(ci.returncode, 1, ci.stdout)
        self.assertIn("[FAIL] evidence_append_only", ci.stdout)


class TestVerdicts(Repo):
    def test_header_green(self):
        self.report("docs/reports/2026-12-06-review.md")
        self.assertGreen(self.run_check("verdict_header"))

    def test_header_red_missing(self):
        self.write("docs/reports/2026-12-06-review.md", "# Review\nLooks good.\n")
        self.assertRed(self.run_check("verdict_header"))

    def test_header_red_bad_verdict(self):
        self.report("docs/reports/2026-12-06-review.md", verdict="LGTM")
        self.assertRed(self.run_check("verdict_header"))

    def test_header_red_short_sha(self):
        self.report("docs/reports/2026-12-06-review.md", sha="abc1234")
        self.assertRed(self.run_check("verdict_header"))

    def test_stale_flag_lists_old_report(self):
        old = (dt.date.today() - dt.timedelta(days=40)).isoformat()
        self.report("docs/reports/old.md", date=old)
        res = checks.stale_flag(self.r, self.base)
        self.assertGreen(res)
        self.assertTrue(any(line.startswith("STALE docs/reports/old.md") for line in res.lines), res.lines)

    def test_stale_flag_quiet_for_fresh_report(self):
        self.report("docs/reports/new.md")
        res = checks.stale_flag(self.r, self.base)
        self.assertFalse(any(line.startswith("STALE") for line in res.lines), res.lines)

    def test_stale_sha_lists_unrelated_sha(self):
        self.report("docs/reports/ghost.md", sha="1" * 40)
        res = self.run_check("stale_sha")
        self.assertGreen(res)
        self.assertTrue(any(line.startswith("STALE docs/reports/ghost.md") for line in res.lines), res.lines)

    def test_stale_sha_quiet_for_ancestor(self):
        self.report("docs/reports/real.md", sha=self.base)
        res = self.run_check("stale_sha")
        self.assertFalse(any(line.startswith("STALE") for line in res.lines), res.lines)


class TestActions(Repo):
    def test_pins_green(self):
        self.assertGreen(self.run_check("pins_sha"))

    def test_pins_red_tag(self):
        self.write(".github/workflows/extra.yml",
                   "on: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n"
                   "    steps:\n      - uses: actions/checkout@v4\n")
        self.assertRed(self.run_check("pins_sha"))

    @unittest.skipUnless(shutil.which("zizmor"), "zizmor not installed")
    def test_zizmor_green(self):
        self.assertEqual(self.run_check("zizmor_clean").status, "OK")

    @unittest.skipUnless(shutil.which("zizmor"), "zizmor not installed")
    def test_zizmor_red_template_injection(self):
        self.write(".github/workflows/bad.yml",
                   "on: pull_request_target\npermissions: {}\njobs:\n  a:\n"
                   "    runs-on: ubuntu-latest\n    permissions:\n      contents: read\n"
                   "    steps:\n"
                   "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1\n"
                   "        with:\n          ref: ${{ github.event.pull_request.head.sha }}\n"
                   "      - run: echo \"${{ github.event.pull_request.title }}\"\n")
        self.assertRed(self.run_check("zizmor_clean"))

    def test_secret_green(self):
        self.assertGreen(self.run_check("secret_scan"))

    def test_secret_red_fake_aws_key(self):
        fake = "AKIA" + "IOSFODNN7" + "EXAMPLE"  # AWS documentation example, built at runtime
        self.write("config/settings.txt", f"aws_access_key_id = {fake}\n")
        self.assertRed(self.run_check("secret_scan"))

    def test_secret_red_fake_private_key(self):
        header = "-----BEGIN " + "OPENSSH PRIVATE KEY" + "-----"
        self.write("keys/id", header + "\nnot-a-real-key\n")
        self.assertRed(self.run_check("secret_scan"))


class TestReviewFindings(Repo):
    """Counter-examples from the independent review of f335ef9."""

    def test_h1_evidence_turned_into_symlink_is_red(self):
        f = "evidence/2026-01-01-base"
        self.write("docs/shadow/a.txt", "REWRITTEN\n")
        os.remove(self.path(f"{f}/a.txt"))
        os.symlink("../../docs/shadow/a.txt", self.path(f"{f}/a.txt"))
        self.commit("type change")
        self.assertRed(self.run_check("evidence_append_only"), because="T evidence/2026-01-01-base/a.txt")
        self.assertRed(self.run_check("manifest_ok"), because="symlink")

    def test_new_evidence_file_as_symlink_is_red(self):
        os.makedirs(self.path("evidence/2026-02-01-link"))
        os.symlink("../../docs/VERDICTS.md", self.path("evidence/2026-02-01-link/v.md"))
        self.commit("symlink evidence")
        self.assertRed(self.run_check("evidence_append_only"), because="symlink evidence/2026-02-01-link/v.md")

    def test_adding_to_existing_folder_is_red(self):
        self.write("evidence/2026-01-01-base/zz-addendum.md", "later\n")
        self.commit("addendum")
        self.assertRed(self.run_check("evidence_append_only"), because="adds to existing folder")

    def test_hidden_folder_manifest_is_checked(self):
        self.write("evidence/.hidden/x.txt", "x\n")
        self.write("evidence/.hidden/MANIFEST.sha256", "0" * 64 + "  x.txt\n")
        self.assertRed(self.run_check("manifest_ok"), because="hash mismatch")

    def test_folder_without_manifest_is_red(self):
        self.write("evidence/2026-02-01-nomanifest/run.log", "x\n")
        self.assertRed(self.run_check("manifest_ok"), because="has no MANIFEST.sha256")

    def test_empty_manifest_is_red(self):
        self.write("evidence/2026-02-01-empty/run.log", "x\n")
        self.write("evidence/2026-02-01-empty/MANIFEST.sha256", "")
        self.assertRed(self.run_check("manifest_ok"), because="lists no files")

    def test_duplicate_manifest_entry_is_red(self):
        self.write("evidence/2026-02-01-dup/run.log", "x\n")
        self.manifest("evidence/2026-02-01-dup", ["run.log", "run.log"])
        self.assertRed(self.run_check("manifest_ok"), because="duplicate entry")

    def test_new_manifest_must_list_every_file(self):
        self.write("evidence/2026-02-01-partial/a.log", "a\n")
        self.write("evidence/2026-02-01-partial/b.log", "b\n")
        self.manifest("evidence/2026-02-01-partial", ["a.log"])
        self.assertRed(self.run_check("manifest_relative"), because="does not list evidence/2026-02-01-partial/b.log")

    def test_markers_only_in_comments_is_red(self):
        wf = self.path(".github/workflows/ci.yml")
        with open(wf, encoding="utf-8") as f:
            text = f.read()
        text = text.replace('git show "$BASE:scripts/ci/checks.py"', "true")
        text += '\n# git show "$BASE:scripts/ci/checks.py"\n'
        with open(wf, "w", encoding="utf-8") as f:
            f.write(text)
        self.assertRed(self.run_check("checker_from_base"), because="no non-comment line")

    def test_direct_run_of_pr_checker_is_red(self):
        wf = self.path(".github/workflows/ci.yml")
        with open(wf, "a", encoding="utf-8") as f:
            f.write("      - run: python3 scripts/ci/checks.py all --base main\n")
        self.assertRed(self.run_check("checker_from_base"), because="runs the PR's own checker")

    def test_type_change_in_protected_path_gets_notice(self):
        os.remove(self.path(".github/dependabot.yml"))
        os.symlink("../docs/VERDICTS.md", self.path(".github/dependabot.yml"))
        self.commit("symlink dependabot")
        res = self.run_check("checker_from_base")
        self.assertTrue(any(".github/dependabot.yml" in line for line in res.lines), res.lines)

    def test_flow_style_uses_is_checked(self):
        self.write(".github/workflows/flow.yml",
                   "on: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n"
                   "    steps:\n      - {uses: actions/checkout@v4}\n")
        self.assertRed(self.run_check("pins_sha"), because="actions/checkout@v4")

    def test_composite_action_under_github_is_checked(self):
        self.write(".github/actions/setup/action.yml",
                   "name: setup\nruns:\n  using: composite\n  steps:\n"
                   "    - uses: some-org/evil-action@main\n")
        self.assertRed(self.run_check("pins_sha"), because="some-org/evil-action@main")

    def test_report_with_bom_is_green(self):
        self.report("docs/reports/bom.md")
        p = self.path("docs/reports/bom.md")
        with open(p, encoding="utf-8") as f:
            text = f.read()
        with open(p, "w", encoding="utf-8-sig") as f:
            f.write(text)
        self.assertGreen(self.run_check("verdict_header"))

    def test_zizmor_missing_in_ci_is_red(self):
        old_path, old_ci = os.environ.get("PATH", ""), os.environ.get("CI")
        os.environ["PATH"] = ""
        os.environ["CI"] = "true"
        try:
            self.assertRed(self.run_check("zizmor_clean"), because="zizmor not installed")
        finally:
            os.environ["PATH"] = old_path
            if old_ci is None:
                os.environ.pop("CI", None)
            else:
                os.environ["CI"] = old_ci


class TestRound2Findings(Repo):
    def test_folder_name_must_match_pattern(self):
        self.write("evidence/Notes/run.log", "x\n")
        self.manifest("evidence/Notes", ["run.log"])
        self.commit("bad name")
        self.assertRed(self.run_check("evidence_append_only"), because="must be named YYYY-MM-DD-")

    def test_case_only_collision_is_red(self):
        self.write("evidence/2026-01-01-BASE/a.txt", "fake\n")
        self.manifest("evidence/2026-01-01-BASE", ["a.txt"])
        self.commit("case clash")
        self.assertRed(self.run_check("evidence_append_only"), because="collides with existing")

    def test_quoted_uses_key_is_checked(self):
        self.write(".github/workflows/q.yml",
                   'on: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n'
                   '    steps:\n      - "uses": some-org/other@v1\n')
        self.assertRed(self.run_check("pins_sha"), because="some-org/other@v1")

    def test_uses_inside_block_scalar_is_not_flagged(self):
        self.write(".github/workflows/b.yml",
                   'on: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n'
                   '    steps:\n      - run: |\n          echo "uses: foo/bar@main"\n'
                   '          uses: also/text@v1\n'
                   '      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n')
        self.assertGreen(self.run_check("pins_sha"))

    def test_uses_after_block_scalar_is_still_checked(self):
        self.write(".github/workflows/b.yml",
                   'on: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n'
                   '    steps:\n      - run: |\n          echo hi\n      - uses: actions/checkout@v4\n')
        self.assertRed(self.run_check("pins_sha"), because="actions/checkout@v4")

    def test_escaped_yaml_key_is_red(self):  # round-3 B1
        self.write(".github/workflows/esc.yml",
                   'on: pull_request\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n'
                   '    steps:\n      - "u\\x73es": actions/checkout@v4\n')
        self.assertRed(self.run_check("pins_sha"), because="escaped YAML key")

    def test_evidence_shadow_dir_is_red(self):  # round-3 M1
        self.write("Evidence/2026-01-01-base/a.txt", "fake\n")
        self.commit("shadow")
        self.assertRed(self.run_check("evidence_append_only"), because="shadows evidence/")

    def test_folder_name_trailing_newline_and_bad_date(self):  # round-3 L1
        for name in ("2026-02-01-ok\n", "9999-99-99-bad", "٢٠٢٦-٠٢-٠١-x"):
            self.assertFalse(checks.FOLDER_RE.fullmatch(name) and checks.parse_date(name[:10]),
                             repr(name))
        self.assertTrue(checks.FOLDER_RE.fullmatch("2026-02-01-ok"))

    def test_folded_name_does_not_hide_uses(self):  # round-4 M3
        self.write(".github/workflows/m3.yml",
                   'on: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n'
                   '    steps:\n      - name: >\n          checkout\n        uses: actions/checkout@v4\n')
        self.assertRed(self.run_check("pins_sha"), because="actions/checkout@v4")

    def test_bom_in_workflow_is_red(self):  # round-4 B2
        with open(self.path(".github/workflows/bom.yml"), "wb") as f:
            f.write(b"\xef\xbb\xbfon: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n"
                    b"    steps:\n      - run: echo hi\n")
        self.assertRed(self.run_check("pins_sha"), because="byte-order mark")

    def test_anchor_alias_tag_and_complex_keys_are_red(self):  # round-4 L3
        for line in ("      - &k uses: actions/checkout@v4", "      - *k : evil/action@main",
                     "      - ? uses", "      - !!str uses: x", "      <<: *defaults"):
            self.write(".github/workflows/odd.yml",
                       "on: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n"
                       f"    steps:\n{line}\n")
            self.assertRed(self.run_check("pins_sha"), because="anchor, alias, tag or complex key")

    def test_uses_inside_run_text_is_not_flagged(self):
        self.write(".github/workflows/t.yml",
                   'on: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n'
                   '    steps:\n      - run: echo uses: nothing\n')
        self.assertGreen(self.run_check("pins_sha"))


@unittest.skipUnless(shutil.which("zizmor"), "zizmor not installed")
class TestZizmorCannotBeSilenced(Repo):
    BAD = ("on: pull_request\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n"
           "    permissions:\n      contents: read\n    steps:\n"
           "      - run: echo \"${{ github.event.pull_request.title }}\"{suffix}\n")

    def test_repo_config_cannot_disable_rule(self):
        self.write(".github/workflows/bad.yml", self.BAD.replace("{suffix}", ""))
        self.write("zizmor.yml", "rules:\n  template-injection:\n    disable: true\n")
        self.write(".github/zizmor.yml", "rules:\n  template-injection:\n    disable: true\n")
        self.assertRed(self.run_check("zizmor_clean"), because="template-injection")

    def test_zizmor_crash_is_red(self):  # round-3 B1
        self.write(".github/workflows/esc.yml",
                   'on: pull_request\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n'
                   '    steps:\n      - "u\\x73es": actions/checkout@v4\n')
        self.assertRed(self.run_check("zizmor_clean"), because="no audit was performed")

    def test_unparseable_workflow_is_red(self):  # round-4 B2
        with open(self.path(".github/workflows/bom.yml"), "wb") as f:
            f.write(b"\xef\xbb\xbfon: pull_request_target\npermissions: {}\njobs:\n  a:\n"
                    b"    runs-on: ubuntu-latest\n    steps:\n"
                    b"      - run: echo \"${{ github.event.pull_request.title }}\"\n")
        self.assertRed(self.run_check("zizmor_clean"))

    def test_inline_ignore_comment_is_not_honoured(self):
        self.write(".github/workflows/bad.yml",
                   self.BAD.replace("{suffix}", " # zizmor: ignore[template-injection]"))
        self.assertRed(self.run_check("zizmor_clean"), because="template-injection")


def workflow_block():
    """The shell script of the 'Run the checker from the base commit' step, dedented."""
    with open(os.path.join(ROOT, ".github/workflows/ci.yml"), encoding="utf-8") as f:
        lines = f.read().splitlines()
    i = next(n for n, l in enumerate(lines) if "name: Run the checker from the base commit" in l)
    j = next(n for n in range(i, len(lines)) if lines[n].strip() == "run: |")
    indent = len(lines[j]) - len(lines[j].lstrip()) + 2
    body = []
    for l in lines[j + 1:]:
        if l.strip() and len(l) - len(l.lstrip()) < indent:
            break
        body.append(l[indent:])
    return "\n".join(body) + "\n"


class TestWorkflowBaseSelection(Repo):
    """Run the workflow's own shell step with the env GitHub would give it."""

    def ci(self, **env):
        script = os.path.join(self.tmp, "step.sh")
        with open(script, "w", encoding="utf-8") as f:
            f.write(workflow_block())
        runner_temp = os.path.join(self.tmp, "runner")
        os.makedirs(runner_temp, exist_ok=True)
        full = {"PATH": os.environ["PATH"], "HOME": self.tmp, "RUNNER_TEMP": runner_temp,
                "EVENT": "pull_request", "PR_BASE": "", "PUSH_BEFORE": "",
                "BOOTSTRAP_BASE": "f" * 40}
        full.update(env)
        return subprocess.run(["bash", script], cwd=self.r, env=full, capture_output=True, text=True)

    def test_pr_against_base_with_checker_is_judged_by_base(self):
        self.write("scripts/ci/checks.py", "import sys\nsys.exit(0)\n")
        self.write("evidence/2026-01-01-base/a.txt", "tampered\n")
        self.commit("sneaky")
        p = self.ci(PR_BASE=self.base)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("[FAIL] evidence_append_only", p.stdout)

    def test_push_with_unknown_before_fails_closed(self):
        p = self.ci(EVENT="push", PUSH_BEFORE="1" * 40)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("not available", p.stdout + p.stderr)

    def test_base_without_checker_fails_closed_unless_bootstrap(self):
        sh(self.r, "git", "checkout", "-q", "--orphan", "empty")
        sh(self.r, "git", "rm", "-rq", "--cached", ".")
        sh(self.r, "git", "commit", "-q", "--allow-empty", "-m", "empty root")
        empty = sh(self.r, "git", "rev-parse", "HEAD")
        sh(self.r, "git", "checkout", "-q", "-f", "pr")
        sh(self.r, "git", "clean", "-qfd")
        p = self.ci(PR_BASE=empty)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("is not the bootstrap commit", p.stdout + p.stderr)

    def test_bootstrap_base_uses_this_commits_checker(self):
        # an empty root commit that is an ancestor of the PR, like the real initial commit
        sh(self.r, "git", "checkout", "-q", "--orphan", "boot")
        sh(self.r, "git", "rm", "-rq", "--cached", ".")
        sh(self.r, "git", "commit", "-q", "--allow-empty", "-m", "initial")
        boot = sh(self.r, "git", "rev-parse", "HEAD")
        sh(self.r, "git", "checkout", "-q", "-f", "pr")
        sh(self.r, "git", "clean", "-qfd")
        sh(self.r, "git", "merge", "-q", "--allow-unrelated-histories", "-m", "join", boot)
        os.environ.pop("CI", None)
        p = self.ci(PR_BASE=boot, BOOTSTRAP_BASE=boot)
        self.assertIn("::notice::bootstrap:", p.stdout + p.stderr)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


class TestAll(Repo):
    def setUp(self):
        super().setUp()
        self._ci = os.environ.pop("CI", None)  # GitHub sets CI=true; zizmor may be absent in the tests job

    def tearDown(self):
        if self._ci is not None:
            os.environ["CI"] = self._ci
        super().tearDown()

    def test_all_green_on_clean_repo(self):
        self.assertEqual(checks.main(["all", "--base", self.base, "--root", self.r]), 0)

    def test_all_red_when_any_check_fails(self):
        self.write("evidence/2026-01-01-base/a.txt", "changed\n")
        self.assertEqual(checks.main(["all", "--base", self.base, "--root", self.r]), 1)

    def test_all_requires_base(self):
        with self.assertRaises(SystemExit):
            checks.main(["all", "--root", self.r])


if __name__ == "__main__":
    unittest.main()
