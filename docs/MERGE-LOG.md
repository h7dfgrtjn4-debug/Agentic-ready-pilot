# Merge log format (gate A, rule 3)

Every merge into `main` adds one new folder — never edit an earlier one:

```
evidence/<YYYY-MM-DD>-merge-pr<N>/
  merge.md
  MANIFEST.sha256        # cd into the folder: sha256sum merge.md > MANIFEST.sha256
```

`merge.md` starts with this header (all fields required, read by
`scripts/kr_report.py`):

```
---
pr: <N, same as the folder name>
head_sha: <40-char PR head SHA that CI and the reviewer checked>
ci_run: <link to the green CI run on head_sha>
ci_status: green
verdict: PASS | PASS WITH FOLLOW-UPS
verdict_report: docs/reports/<file>.md
merged_sha: <40-char merge commit SHA on main>
merged_at: <YYYY-MM-DD>
merged_by: <GitHub handle of the person who merged>
---
```

The merge commit does not exist until after the merge, so the log is added in
the next PR (or a follow-up commit straight after the merge, which CI on the
push to `main` checks).

## Weekly audit (gate rule 4)
```
python3 scripts/kr_report.py --since <pilot-start-SHA> --false-positives <N> --strict
```
Exit 1 = a stop rule is hit (a red or unreviewed merge, a changed evidence
file, or an invalid merge log). `ci_status` is self-reported in the log; the
reviewer confirms it against the `ci_run` link during the audit.
