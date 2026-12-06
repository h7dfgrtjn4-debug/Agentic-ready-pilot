# Evidence: PR-2 kr_report — review fixes (review verdict REVISE on 4415617)

- Checked SHA: `f6b9be9943899a004e2baf2c49b1e8086d39c0ca` (branch `feat/kr-report`, includes skeleton up to 0c8e695).
- Reviewer report (verbatim): `docs/reports/2026-12-06-pr2-kr-report-round1.md`.
- Contract: `contract.md` (handoff contract for this PR).

| Finding | Fix (commit 5f… on feat/kr-report) | Test |
|---|---|---|
| B1 misnamed red merge log silently skipped | any evidence folder named *merge* or holding merge.md must be a valid log | test_b1_* (2) |
| B2 duplicate key, later value wins | duplicate keys invalid | test_b2_duplicate_key_is_invalid |
| B3 six logs for one PR / made-up merged_sha | one log per PR; merged_sha in history with head_sha as a parent; report must exist and match | test_b3_* (2), test_head_must_be_parent_of_merge, test_report_must_exist_and_match |
| KR2 over-credit (mixed asserts, comments) | AST: assertRed(...) and assertGreen(...) must wrap the check | test_kr2_needs_red_and_green_wrapping_the_same_check |
| non-UTF-8 crash, --since not ancestor, -m reliance, Evidence/ case | invalid not crash; ancestor check; --full-history; icase pathspec | 3 tests |

| File | Result |
|---|---|
| `unittest.log` | all tests OK |
| `kr-report.log` | KR1 13, KR2 13 met, no stop rule, exit 0 |
