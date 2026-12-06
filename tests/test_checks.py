"""Every check is shown RED on a known-bad input and GREEN on a good one.

Each test builds a throwaway git repo from this repo's files, commits it as
the base, then changes it the way a pull request would.
"""
import datetime as dt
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

    def assertRed(self, res):
        self.assertEqual(res.status, "FAIL", "\n".join(res.lines))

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


class TestAll(Repo):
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
