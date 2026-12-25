# Handoff contract — PR-2 `feat/kr-report` (vertical slice)

```
ROLE: Builder for agentic-ready-pilot (this slice: Claude AI Office, because Codex
      has no access to the repo yet). Reviewer: fresh-context sub-agent. Owner = Yacht.
REPO: agentic-ready-pilot · base main (after PR-1 skeleton) · branch feat/kr-report
TRACKING: the PR itself.
AUTHORIZATION: Owner 2026-12-06 04:58 ICT — branch + PR only, no merge.

OBJECTIVE: The pilot's key results (PRD §6) can be measured from the repo with one
command, and the weekly audit (gate rule 4) fails when a stop rule is hit.

DEFINITIONS:
- "merge log" = evidence/<YYYY-MM-DD>-merge-pr<N>/merge.md in docs/MERGE-LOG.md format.
- "red merge" = merge log with ci_status != green or verdict not PASS / PASS WITH FOLLOW-UPS.
- "stop rule hit" = red merge, invalid merge log, or an existing evidence file changed
  since the pilot start ref.

SUCCESS PREDICATE:
- `python3 scripts/kr_report.py --since <ref>` prints KR1-KR7 with value, target, status.
- `--strict` exits 1 when a stop rule is hit and 0 otherwise.
- docs/MERGE-LOG.md defines every merge.md field kr_report reads.
- No change under scripts/ci/ or .github/ (no protected-path approval needed).

DOES NOT COUNT AS DONE:
- (standard list from 02-HANDOFF-CONTRACT.md)
- A KR that is only shown "met" and never "not met" in a test
- KR numbers typed by hand instead of computed from the repo

CHECKS:
- kr_tests: python3 -m unittest tests.test_kr_report -> 10 OK, including not-met and
  strict-exit-1 cases
- ci_base_checker: base-commit checker all --base main -> 13/13, no protected-path NOTICE
- slice_strict: kr_report --strict on a simulated main with a red merge -> exit 1

SURFACES: Editable = scripts/kr_report.py, docs/MERGE-LOG.md, tests/test_kr_report.py,
AGENTS.md rules 3-4 · Append-only = evidence/<new folder>/ · Human-controlled = merge
RETURN WHEN: all checks pass on the PR head SHA.   RETRY CAP: 2.
```
