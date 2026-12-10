# Evidence: CI simulation on 11 pull requests

- What: each case clones the repo, branches from base `31f24d1`, makes one PR-style
  change, then runs the checker loaded from the **base** commit — the same thing
  `.github/workflows/ci.yml` does with `git show "$BASE:scripts/ci/checks.py"`.
- Where: Claude cloud workspace, not GitHub Actions.
- Result: 11/11 cases matched the expected colour (`ci-sim.log`).

| # | PR change | Expected | Failing checks |
|---|---|---|---|
| 1 | docs only | green | — |
| 2 | new evidence folder with relative manifest | green | — |
| 3 | edit an existing evidence file | red | evidence_append_only, manifest_ok |
| 4 | rename an existing evidence file | red | evidence_append_only, manifest_ok |
| 5 | replace checker with `sys.exit(0)` + edit evidence | red | evidence_append_only, manifest_ok (the PR's own checker exits 0) |
| 6 | CLAUDE.md copied instead of symlinked | red | symlinks_ok |
| 7 | action pinned to `@v4` | red | pins_sha, zizmor_clean |
| 8 | fake AWS key (AWS documentation example) | red | secret_scan |
| 9 | new manifest with absolute paths | red | manifest_relative |
| 10 | report with malformed verdict header | red | verdict_header |
| 11 | report on a SHA not in history | green, listed STALE | — (by design: listed, not red) |

Not shown here: a PR that edits `.github/workflows/ci.yml` to stop running the
checker. On this plan (no ruleset) that PR would run its own workflow; the
mitigation is AGENTS.md gate rule 5 (Owner approves protected-path PRs) and the
`checker_from_base` NOTICE. This is a known limit, not a pass.
