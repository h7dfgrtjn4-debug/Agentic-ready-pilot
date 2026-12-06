"""kr_report.py: each KR shown met and not met, and --strict exits 1 on a stop rule."""
import importlib.util
import os
import shutil

from test_checks import ROOT, Repo, sh

spec = importlib.util.spec_from_file_location("kr_report", os.path.join(ROOT, "scripts", "kr_report.py"))
kr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kr)

SHA_A = "a" * 40
SHA_B = "b" * 40


class KRRepo(Repo):
    def setUp(self):
        super().setUp()
        shutil.copytree(os.path.join(ROOT, "tests"), self.path("tests"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(os.path.join(ROOT, "scripts", "kr_report.py"), self.path("scripts/kr_report.py"))
        self.commit("tests + kr_report")
        self.start = sh(self.r, "git", "rev-parse", "HEAD")

    def pr_merge(self, n, ci_status="green", verdict="PASS", folder=None, drop=None,
                 extra_lines="", report_verdict=None, merged_override=None, head_override=None,
                 write_report=True):
        """A real merge: feature branch -> --no-ff merge into 'pr', then the records
        (reviewer report + merge log) in a follow-up commit, as docs/MERGE-LOG.md says."""
        sh(self.r, "git", "checkout", "-q", "-b", f"f{n}")
        self.write(f"feature/f{n}.txt", f"feature {n}\n")
        self.commit(f"feature {n}")
        head = sh(self.r, "git", "rev-parse", "HEAD")
        sh(self.r, "git", "checkout", "-q", "pr")
        sh(self.r, "git", "merge", "-q", "--no-ff", "-m", f"Merge PR #{n}", f"f{n}")
        merged = sh(self.r, "git", "rev-parse", "HEAD")
        report = f"docs/reports/2026-12-06-pr{n}.md"
        if write_report:
            self.report(report, verdict=report_verdict or verdict, sha=head)
        fields = {"pr": str(n), "head_sha": head_override or head,
                  "ci_run": f"https://example.invalid/run/{n}", "ci_status": ci_status,
                  "verdict": verdict, "verdict_report": report,
                  "merged_sha": merged_override or merged, "merged_at": "2026-12-06",
                  "merged_by": "owner-handle"}
        if drop:
            fields.pop(drop)
        folder = folder or f"evidence/2026-12-06-merge-pr{n}"
        body = "---\n" + "".join(f"{k}: {v}\n" for k, v in fields.items()) + extra_lines + "---\n"
        self.write(f"{folder}/merge.md", body)
        self.manifest(folder, ["merge.md"])
        self.commit(f"records PR {n}")
        return head, merged

    def merge_log(self, n, **kw):  # backwards-compatible name used by the tests below
        return self.pr_merge(n, **kw)

    def run_kr(self, *extra):
        return kr.main(["--since", self.start, "--root", self.r, *extra])

    def text(self):
        return kr.report(self.r, self.start)[0]

    def row(self, key):
        return next(line for line in self.text().splitlines() if line.startswith(f"| {key} |"))


class TestKR(KRRepo):
    def test_clean_repo_kr1_kr2_met_and_no_stop(self):
        self.assertIn("| 13 | 13 | met |", self.row("KR1"))
        self.assertIn("| 13 | 13 | met |", self.row("KR2"))
        self.assertIn("no stop rule hit", self.text())
        self.assertEqual(self.run_kr("--strict"), 0)

    def test_kr2_not_met_when_a_red_test_is_missing(self):
        # keep only one test file that proves a single check
        shutil.rmtree(self.path("tests"))
        self.write("tests/test_only.py",
                   "class T:\n"
                   "    def test_r(self):\n        self.assertRed(self.run_check(\"size_budget\"))\n"
                   "    def test_g(self):\n        self.assertGreen(self.run_check(\"size_budget\"))\n"
                   "    def test_g2(self):\n        self.assertGreen(self.run_check(\"pins_sha\"))\n")
        self.assertIn("| 1 | 13 | not met |", self.row("KR2"))
        self.assertIn("KR2 not yet proven:", self.text())
        self.assertIn("pins_sha", self.text())

    def test_green_pass_merge_counts_for_kr6(self):
        self.merge_log(1)
        self.assertIn("| 1 | ≥ 6 | not met |", self.row("KR6"))
        self.assertIn("| 0 | 0 | met |", self.row("KR3"))
        self.assertEqual(self.run_kr("--strict"), 0)

    def test_six_good_merges_meet_kr6(self):
        for n in range(1, 7):
            self.merge_log(n)
        self.assertIn("| 6 | ≥ 6 | met |", self.row("KR6"))

    def test_merge_on_red_ci_is_kr3_and_stops(self):
        self.merge_log(2, ci_status="red")
        self.assertIn("| 1 | 0 | not met |", self.row("KR3"))
        self.assertIn("STOP RULE HIT", self.text())
        self.assertEqual(self.run_kr("--strict"), 1)
        self.assertEqual(self.run_kr(), 0)  # without --strict it only reports

    def test_merge_without_pass_is_kr3(self):
        self.merge_log(3, verdict="REVISE")
        self.assertIn("| 1 | 0 | not met |", self.row("KR3"))

    def test_invalid_merge_log_stops(self):
        self.merge_log(4, drop="ci_run")
        self.assertIn("invalid merge log:", self.text())
        self.assertIn("missing ci_run", self.text())
        self.assertEqual(self.run_kr("--strict"), 1)

    def test_pr_number_must_match_folder(self):
        self.merge_log(5, folder="evidence/2026-12-06-merge-pr9")
        self.assertIn("does not match folder pr9", self.text())

    def test_changed_evidence_since_start_is_kr4(self):
        self.write("evidence/2026-01-01-base/a.txt", "changed\n")
        self.commit("tamper")
        self.assertIn("| 1 | 0 | not met |", self.row("KR4"))
        self.assertIn("KR4 change: M evidence/2026-01-01-base/a.txt", self.text())
        self.assertEqual(self.run_kr("--strict"), 1)

    def test_evidence_added_during_pilot_then_edited_is_kr4(self):
        self.write("evidence/2026-02-01-new/run.log", "ok\n")
        self.manifest("evidence/2026-02-01-new", ["run.log"])
        self.commit("add during pilot")
        self.write("evidence/2026-02-01-new/run.log", "edited later\n")
        self.commit("edit later")
        self.assertIn("| 1 | 0 | not met |", self.row("KR4"))
        self.assertIn("M evidence/2026-02-01-new/run.log", self.text())

    def test_edit_inside_merged_branch_is_kr4(self):
        sh(self.r, "git", "checkout", "-q", "-b", "side")
        self.write("evidence/2026-01-01-base/b.txt", "edited on a branch\n")
        self.commit("edit on branch")
        sh(self.r, "git", "checkout", "-q", "pr")
        sh(self.r, "git", "merge", "-q", "--no-ff", "-m", "merge side", "side")
        self.assertIn("M evidence/2026-01-01-base/b.txt", self.text())

    def test_new_evidence_only_is_not_kr4(self):
        self.write("evidence/2026-02-01-new/run.log", "ok\n")
        self.manifest("evidence/2026-02-01-new", ["run.log"])
        self.commit("add")
        sh(self.r, "git", "checkout", "-q", "-b", "side2")
        self.write("evidence/2026-02-02-more/x.log", "x\n")
        self.manifest("evidence/2026-02-02-more", ["x.log"])
        self.commit("add more")
        sh(self.r, "git", "checkout", "-q", "pr")
        sh(self.r, "git", "merge", "-q", "--no-ff", "-m", "merge side2", "side2")
        self.assertIn("| 0 | 0 | met |", self.row("KR4"))

    # --- PR-2 review findings (REVISE on 4415617) ---
    def test_b1_misnamed_merge_folder_is_invalid_not_skipped(self):
        self.pr_merge(1, ci_status="red", folder="evidence/2026-12-06-merge-PR1")
        self.assertIn("expected evidence/<YYYY-MM-DD>-merge-pr<N>/merge.md", self.text())
        self.assertEqual(self.run_kr("--strict"), 1)

    def test_b1_folder_without_merge_word_but_with_merge_md_is_checked(self):
        self.pr_merge(1, ci_status="red", folder="evidence/2026-12-06-records")
        self.assertIn("evidence/2026-12-06-records: expected", self.text())
        self.assertEqual(self.run_kr("--strict"), 1)

    def test_b2_duplicate_key_is_invalid(self):
        self.pr_merge(1, ci_status="red", extra_lines="ci_status: green\n")
        self.assertIn("duplicate key ci_status", self.text())
        self.assertEqual(self.run_kr("--strict"), 1)

    def test_b3_second_log_for_same_pr_is_invalid(self):
        self.pr_merge(1)
        self.write("evidence/2026-12-07-merge-pr1/merge.md",
                   open(self.path("evidence/2026-12-06-merge-pr1/merge.md")).read())
        self.manifest("evidence/2026-12-07-merge-pr1", ["merge.md"])
        self.commit("copy log")
        self.assertIn("second log for PR 1", self.text())
        self.assertIn("| 1 | ≥ 6 | not met |", self.row("KR6"))

    def test_b3_made_up_merged_sha_is_invalid(self):
        self.pr_merge(1, merged_override="c" * 40)
        self.assertIn("merged_sha is not a commit in the history of HEAD", self.text())
        self.assertEqual(self.run_kr("--strict"), 1)

    def test_head_must_be_parent_of_merge(self):
        self.pr_merge(1, head_override=self.base)
        self.assertIn("head_sha is not the second parent of merged_sha", self.text())

    def test_report_must_exist_and_match(self):
        self.pr_merge(1, write_report=False)
        self.assertIn("not found", self.text())
        self.pr_merge(2, verdict="PASS", report_verdict="REVISE")
        self.assertIn("differs from the report's 'REVISE'", self.text())

    def test_non_utf8_merge_log_is_invalid_not_a_crash(self):
        self.pr_merge(1)
        with open(self.path("evidence/2026-12-06-merge-pr1/merge.md"), "ab") as f:
            f.write(b"\xff\xfe bad bytes\n")
        self.assertIn("evidence/2026-12-06-merge-pr1/merge.md:", self.text())

    def test_kr2_needs_red_and_green_wrapping_the_same_check(self):
        shutil.rmtree(self.path("tests"))
        self.write("tests/test_only.py",
                   "class T:\n"
                   "    def test_mixed(self):\n"
                   "        self.assertRed(self.run_check(\"size_budget\"))\n"
                   "        self.assertGreen(self.run_check(\"pins_sha\"))\n"
                   "    def test_comment_only(self):\n"
                   "        # self.assertRed(self.run_check(\"pins_sha\"))\n"
                   "        self.assertGreen(self.run_check(\"secret_scan\"))\n")
        self.assertIn("| 0 | 13 | not met |", self.row("KR2"))

    def test_since_must_be_an_ancestor(self):
        sh(self.r, "git", "checkout", "-q", "--orphan", "other")
        sh(self.r, "git", "commit", "-q", "--allow-empty", "-m", "unrelated")
        other = sh(self.r, "git", "rev-parse", "HEAD")
        sh(self.r, "git", "checkout", "-q", "-f", "pr")
        with self.assertRaises(SystemExit):
            kr.report(self.r, other)

    def test_case_variant_evidence_path_counts_for_kr4(self):
        self.write("Evidence/2026-01-01-base/a.txt", "x\n")
        self.commit("add shadow")
        self.write("Evidence/2026-01-01-base/a.txt", "y\n")
        self.commit("edit shadow")
        self.assertIn("M Evidence/2026-01-01-base/a.txt", self.text())

    # --- PR-2 round-2 findings (REVISE on d6c1cbf) ---
    def test_n1_logs_reusing_one_merge_are_invalid(self):
        head, merged = self.pr_merge(1)
        body = open(self.path("evidence/2026-12-06-merge-pr1/merge.md")).read()
        for n in range(2, 7):
            self.write(f"evidence/2026-12-06-merge-pr{n}/merge.md", body.replace("pr: 1", f"pr: {n}"))
            self.manifest(f"evidence/2026-12-06-merge-pr{n}", ["merge.md"])
        self.commit("five copies")
        self.assertIn("| 1 | ≥ 6 | not met |", self.row("KR6"))
        self.assertIn("merged_sha already used by", self.text())
        self.assertEqual(self.run_kr("--strict"), 1)

    def test_head_as_first_parent_is_invalid(self):
        sh(self.r, "git", "checkout", "-q", "-b", "f1")
        self.write("feature/x.txt", "x\n"); self.commit("feature")
        sh(self.r, "git", "checkout", "-q", "pr")
        before = sh(self.r, "git", "rev-parse", "HEAD")
        sh(self.r, "git", "merge", "-q", "--no-ff", "-m", "merge", "f1")
        merged = sh(self.r, "git", "rev-parse", "HEAD")
        self.report("docs/reports/r1.md", sha=before)
        self.write("evidence/2026-12-06-merge-pr1/merge.md",
                   f"---\npr: 1\nhead_sha: {before}\nci_run: x\nci_status: green\nverdict: PASS\n"
                   f"verdict_report: docs/reports/r1.md\nmerged_sha: {merged}\nmerged_at: 2026-12-06\n"
                   "merged_by: o\n---\n")
        self.manifest("evidence/2026-12-06-merge-pr1", ["merge.md"])
        self.commit("records")
        self.assertIn("not the second parent", self.text())

    def test_report_outside_docs_reports_is_invalid(self):
        self.pr_merge(1)
        p = self.path("evidence/2026-12-06-merge-pr1/merge.md")
        body = open(p).read().replace("docs/reports/2026-12-06-pr1.md", "evidence/2026-12-06-merge-pr1/merge.md")
        self.write("evidence/2026-12-07-merge-pr2/merge.md", body.replace("pr: 1", "pr: 2"))
        self.manifest("evidence/2026-12-07-merge-pr2", ["merge.md"])
        self.commit("bad report path")
        self.assertIn("verdict_report must be a .md file under docs/reports/", self.text())

    def test_false_positives_input(self):
        self.assertIn("| n/a | ≤ 2 | — |", self.row("KR5"))
        text = kr.report(self.r, self.start, false_positives=3)[0]
        self.assertIn("| 3 | ≤ 2 | not met |", next(l for l in text.splitlines() if l.startswith("| KR5 |")))
