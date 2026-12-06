# Evidence: vertical slice of the pilot (contract → CI → verdict → merge → audit)

What ran (`slice.log`, script `run-slice.sh`, throwaway clone):

| # | Layer | Result |
|---|---|---|
| 1 | PR-1 skeleton → main, workflow's own shell step | GREEN via the one-time bootstrap path, 13/13 |
| 2 | Reviewer verdict on PR-1 head `0c8e695` (real, round 5) | PASS WITH FOLLOW-UPS (`verdict-pr1-round5.md`) |
| 3 | Gate A → merge commit (SIMULATED owner) → push CI | GREEN |
| 4 | Records: report + `merge-pr1` log → push CI | GREEN (base checker now from main) |
| 5 | PR-2 kr_report → main, judged by main's checker | GREEN, 13/13 |
| 6 | Reviewer verdict on PR-2 head `d6c1cbf` (real, round 2) | REVISE (`verdict-pr2-round2.md`) → gate A says do not merge |
| 7 | Weekly audit (`kr_report.py --strict`) | KR1 13, KR2 13, KR3 0, KR4 0, KR6 1/6 → exit 0 |
| 8 | Negative: PR-2 merged anyway despite REVISE (SIMULATED violation) | audit KR3 = 1 → STOP RULE HIT, exit 1 |
| 9 | Negative: PR-3 edits old evidence, merged on red CI (SIMULATED violation) | PR CI RED; push CI RED; audit KR4 = 1 → exit 1 |

Real: code, base-commit checker, workflow step, reviewer verdicts, audit.
SIMULATED: GitHub Actions (run locally with GitHub's env) and every merge.
Merge logs written by the slice say `SIMULATED` and live only in the throwaway clone.

Found by the slice and fixed before this run: KR4 missed evidence added during the
pilot and edited later (commit 916259d).
Known limit shown by step 9: a merge with no log is not counted in KR3; it is caught
here only because it also changed evidence (KR4) and turned push CI red.
`contract-pr2.md` is the handoff contract the PR-2 work was done against.
