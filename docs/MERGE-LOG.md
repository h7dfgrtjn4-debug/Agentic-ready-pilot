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

The merge commit does not exist until after the merge, so the log and the
reviewer's report are added in a follow-up commit straight after the merge
(CI on the push to `main` checks it). Do not commit the report into the PR
itself: that moves the PR head away from the report's `verified_sha`.

`scripts/kr_report.py` treats a log as invalid (a stop rule under `--strict`)
when: the folder is not `<YYYY-MM-DD>-merge-pr<N>` but is named *merge* or holds a
`merge.md`; a field is missing or repeated; `pr` differs from the folder; a second
log exists for the same PR, or reuses another log's `head_sha` or `merged_sha`;
`merged_sha` is not in the history of HEAD; `head_sha` is not the merge commit's
second parent; `verdict_report` is not a `.md` file under `docs/reports/`, is
missing, or its `verified_sha` / `verdict` differ from the log.
Not checkable locally: whether `ci_run` really was green, whether the report is
genuine, and merges that have no log at all.

## Weekly audit (gate rule 4)
```
python3 scripts/kr_report.py --since <pilot-start-SHA> --false-positives <N> --strict
```
Exit 1 = a stop rule is hit (a red or unreviewed merge, a changed evidence
file, or an invalid merge log). `ci_status` is self-reported in the log;
Independent QA confirms it against the `ci_run` link during the audit.
