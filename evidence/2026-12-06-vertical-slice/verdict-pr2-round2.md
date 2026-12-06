---
verdict: REVISE
verified_sha: d6c1cbfe2bd45c0dc01aff50a666f1847202c831
verified_at: 2026-12-06
verify_cmd: python3 -m unittest discover -s tests && python3 scripts/kr_report.py --since d0d1f6d95371ae780b25161271a6c93fe5b305b7 --strict
---

# Review: PR-2 kr_report (round 2)

Reviewer: fresh-context Claude sub-agent (not the builder; same model family)

Baseline: 102 tests OK; `verify_cmd` prints KR1–KR7, exit 0. Nothing under scripts/ci/ or .github/ changed. A shallow clone exits 1 with a clear message (fails safe).

## Round-1 findings (re-run in repo copies; real merge f6b9be9)

- B1 fixed: `…-merge-PR1/` and `merge-pr1/` are now invalid, exit 1.
- B2 fixed: a duplicate `ci_status` key is invalid, exit 1.
- B3 partly fixed: a second log for the same PR number is invalid, and the made-up `bbbb…` merged_sha is invalid. See N1.
- F3 fixed (`--since` must be an ancestor of HEAD). F4 fixed (`--full-history`).

## Blocking

**N1. KR6 still counts one merge many times.** Repro: six folders `2026-12-0{1..6}-merge-pr{1..6}`, each with `merged_sha: f6b9be9…`, `head_sha: 0c8e695…` and one PASS report. Result: KR6 = 6 "met", no invalid logs, `--strict` exit 0. f6b9be9 is a merge of skeleton into the feature branch, not a PR merge into main. Same symptom as round-1 B3; my round-1 fix ("count each PR number once") was incomplete. Fix (about 5 lines): reject a merged_sha or head_sha that another log already uses. Optionally also require the commit subject to read `Merge pull request #<pr>`.

## Follow-ups

- N2 (low): head_sha may be the first parent. Require `parents[1]`.
- N3 (low): `verdict_report` can be any path: `/tmp/x.md` outside the repo, or the merge.md itself with `verified_sha` added (both accepted, exit 0). Require a tracked file under `docs/reports/`. Whether the report is genuine, or CI was green on head_sha, cannot be checked locally.
- N5 (medium): a real merge with no log is invisible: KR3 = 0, exit 0. Checkable locally: compare first-parent merges on main since `--since` with the logs, allowing the newest to be unlogged.
- N6 (doc): this repo's own flow makes a legitimate log invalid: review X, commit the report (head becomes Y), merge, and Y ≠ X fails (exit 1, fails safe). MERGE-LOG.md should say the report lands with the log after the merge.
- N7 (low): `evidence/2026-12-06-pr1/MERGE.md` and `evidence/2026-12-06-pr1/sub/merge.md` with `ci_status: red` are ignored (exit 0). Each needs two naming mistakes.
- Doc: MERGE-LOG.md omits two rules the code checks: the report's `verdict`/`verified_sha` must match, and head_sha must be a parent of merged_sha.
