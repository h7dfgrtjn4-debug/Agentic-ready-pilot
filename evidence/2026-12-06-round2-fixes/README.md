# Evidence: round-2 follow-ups (review verdict PASS WITH FOLLOW-UPS on a6b308f)

- Checked SHA: `15050065b6a00bd9b1f71d6e6d58c8f9a1c06ae2` (branch `skeleton`).
- Where: Claude cloud workspace, not GitHub Actions.
- Reviewer of round 2: same fresh-context sub-agent as round 1. Round-1 findings
  H1, M1–M6, L1, L3 re-run and confirmed fixed; L2 partly (fixed here).

| Round-2 finding | Fix | Proof |
|---|---|---|
| M: daily merge log forced edits to existing evidence | one new folder per merge `evidence/<date>-merge-pr<N>/` (AGENTS.md rule 3, PR template) | design; append-only check unchanged |
| M: case-only folder clash (Mac checkout overlays old evidence) | new folders must match `YYYY-MM-DD-<lowercase-slug>`; casefold/NFC clash with an existing folder is red | `test_case_only_collision_is_red`, `test_folder_name_must_match_pattern` |
| M: bootstrap test passed with bootstrap path broken | asserts exit 0 + `::notice::bootstrap:` | `mutation.log`: mutated workflow → test FAILS |
| L: dropped push runs on main | concurrency group per SHA for push events | workflow |
| L: `USES_RE` gaps | quoted key checked; `uses:` inside run text ignored | 2 tests |
| L: `checker_from_base` satisfiable by text | accepted as a documented static check (README) | — |

| File | Result |
|---|---|
| `unittest.log` | 68 tests OK |
| `checks-all.log` | 13/13 not failing, base d0d1f6d, clean tree |
| `zizmor.log` | no findings (auditor, no config, no ignores, all inputs) |
| `mutation.log` | broken bootstrap branch is caught by the test |
| `ci-sim.log` | 16/16 PR cases expected colour, base = this SHA |
