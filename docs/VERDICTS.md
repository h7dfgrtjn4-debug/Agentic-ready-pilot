# Verdicts

Every report in `docs/reports/` starts with a header that names the verdict
and the exact commit it was checked on. CI check `verdict_header` turns red
when the header is missing or malformed.

| Verdict | Meaning | Who may set it |
|---|---|---|
| PASS | Every success predicate and check holds on `verified_sha`. | Reviewer or independent QA, never the builder |
| PASS WITH FOLLOW-UPS | Passes; non-blocking findings are listed with owners. | Reviewer or independent QA |
| REVISE | A check failed or a success predicate does not hold. The report names the failing check, the narrower scope, the acceptance criteria and the retry cap. | Reviewer or independent QA |
| BLOCKED | Cannot be checked: a precondition, access or human decision is missing. | Anyone, with the reason |
| STALE | The proof is out of date: `verified_sha` is not in the history of HEAD, or `verified_at` is more than 30 days old. Re-run `verify_cmd` to restore a real verdict. | Anyone |

## Header
```
---
verdict: PASS
verified_sha: 0123456789abcdef0123456789abcdef01234567
verified_at: 2026-12-06
verify_cmd: python3 scripts/ci/checks.py all --base origin/main
---
```

## STALE detection
- `stale_flag` lists reports whose `verified_at` is over 30 days old.
- `stale_sha` lists reports whose `verified_sha` is not an ancestor of HEAD.
- Both list in the CI summary and do not turn CI red: age alone does not prove
  a result wrong, and squash merges drop SHAs from history. Set the verdict to
  STALE or re-run the check.

## Rules
1. A verdict counts only with a link to the run on `verified_sha`.
2. A finding blocks only with evidence (failing check, counter-example,
   reproduction). Other findings are non-blocking follow-ups.
3. The builder never sets PASS on their own work.
4. Never change an existing report's verdict to make CI green; add a new report.
