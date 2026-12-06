---
verdict: REVISE
verified_sha: 4415617a446093c038882801603badab3136d3e9
verified_at: 2026-12-06
verify_cmd: python3 -m unittest discover -s tests && python3 scripts/kr_report.py --since d0d1f6d95371ae780b25161271a6c93fe5b305b7 --strict
---

# Review: PR-2 kr_report

Reviewer: fresh-context Claude sub-agent (not the builder; same model family)

Baseline: 87 tests OK; `--since d0d1f6d --strict` prints KR1–KR7, exit 0. Diff vs f4b947e touches no file under scripts/ci/ or .github/.

KR4 held (exit 1) against side-branch edit-then-revert, `-s ours`, octopus, evil merge, delete+re-add, and removing evidence/.

## Blocking (reproduced in throwaway repos)

**B1. A red merge log in a misnamed folder is ignored (strict exits 0).** The glob `evidence/*-merge-pr*` is case-sensitive and needs a `-` before `merge`. A log at `evidence/2026-12-06-merge-PR1/merge.md` or `evidence/merge-pr1/merge.md` with `ci_status: red`, `verdict: REVISE` gives KR3 = 0, nothing listed as invalid, and exit 0. Fix: flag any `merge.md` under evidence/ outside a folder matching `MERGE_DIR_RE` as invalid.

**B2. With a duplicate key, the later value wins.** A header with `ci_status: red` followed by `ci_status: green` is read as green, so KR3 = 0 and exit 0. Fix: treat a repeated key as an invalid merge log.

**B3. KR6 can be inflated.** Six folders `2026-12-0{1..6}-merge-pr1`, all green + PASS, show KR6 = 6 "met" for one PR. `merged_sha` is not checked to exist in HEAD's history, so the fake `bbbb…` is accepted. Fix: count each PR number once, flag duplicates as invalid, and require `git merge-base --is-ancestor <merged_sha> HEAD`.

## Follow-ups (do not block)

- F1 (medium). KR2's static scan credits every check named in a test function. A test with `assertRed(run_check("size_budget"))` and `assertGreen(run_check("pins_sha"))` marks both checks proven, and so does a comment containing `assertRed(`: 3 credited, 0 real. It also counts skipped tests (zizmor green is `skipUnless`) and failing ones. Fix: pair each assert with its own `run_check` through the AST, or use a real test run.
- F2 (low). A non-UTF-8 merge.md or test file crashes the script with a traceback. The exit code is still 1, so this fails safe.
- F3 (low). `--since` is not checked to be an ancestor of HEAD. A wrong ref silently narrows KR4. Fix: require `merge-base --is-ancestor`.
- F4 (low). KR4 depends on `git log -m` turning off history simplification. Without `-m`, git 2.43 shows nothing for the side-branch edit-then-revert case. Add `--full-history` so the result does not depend on the git version.
- F5 (low). `Evidence/2026-01-01-base/a.txt` (a different case) is not counted. It overwrites the real file on a case-insensitive checkout. CI covers this; KR4 does not.
- F6 (doc). docs/MERGE-LOG.md describes these as required, but the code does not check them: `merged_sha` "on main", `ci_run` "green run on head_sha", `verdict_report` existing and matching head_sha, MANIFEST.sha256. The doc should say these are reviewer-checked, or the code should check them.
