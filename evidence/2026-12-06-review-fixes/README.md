# Evidence: fixes after independent review (REVISE on f335ef9)

- Checked SHA: `7b60940579733cf0ed2d110b0d0d002c02223238` (branch `skeleton`).
- Where: Claude cloud workspace, not GitHub Actions.
- Reviewer: fresh-context Claude sub-agent (not the builder's context, but the
  same model family — the HQ brief prefers a different family, so Codex or Grok
  should still review this PR).

## Review verdict on f335ef9: REVISE
| Sev | Finding | Fix in 7b60940 | Proof |
|---|---|---|---|
| High | Evidence file turned into a symlink passed every check | diff `--no-renames`, fail on anything but new files in new folders; symlinks under evidence/ rejected; manifest hashes with `O_NOFOLLOW` | tests `test_h1_*`, `test_new_evidence_file_as_symlink_is_red`; ci-sim case 12 |
| Med | Unit tests red on GitHub (CI=true, no zizmor) | tests clear `CI`; separate red test for missing zizmor in CI | `test_zizmor_missing_in_ci_is_red` |
| Med | Fallback to PR's own checker not limited to bootstrap | fail closed; only `BOOTSTRAP_BASE` (initial commit) may lack a checker; `pull_request` limited to `main` | `TestWorkflowBaseSelection` (runs the workflow's own shell step) |
| Med | Repo `zizmor.yml` / inline ignores silenced zizmor | `--no-config --no-ignores --collect=all` | `TestZizmorCannotBeSilenced`; ci-sim case 14 |
| Med | `checker_from_base` fooled by markers in comments | ignores comments, rejects direct PR-checker runs, message says "static check" | `test_markers_only_in_comments_is_red`, `test_direct_run_of_pr_checker_is_red` |
| Med | Manifest gaps (hidden dirs, no/empty manifest, unlisted, duplicates, add to old folder) | all now red | 6 tests; ci-sim cases 13, 16 |
| Med | `pins_sha` missed flow-style `uses:` and `.github/actions/*/action.yml` | regex + walk include both | 2 tests; ci-sim case 15 |
| Low | rebase also drops SHAs; cancel on main; BOM; pip hashes | merge commits only; no cancel on main; BOM stripped; `--require-hashes` | `test_report_with_bom_is_green`; workflow |

## Runs
| File | Result |
|---|---|
| `unittest.log` | 63 tests OK |
| `checks-all.log` | 13/13 not failing (clean tree, base d0d1f6d) |
| `zizmor.log` | no findings (auditor persona, no config, no ignores, all inputs) |
| `ci-sim.log` | 16/16 PR cases got the expected colour |

Still open (documented in README): a PR that rewrites `ci.yml` itself; secret
scan skips NUL-byte and > 1 MB files; this branch has not run on GitHub Actions.
Note: `checks-all.log` was first captured while this folder was half-written and
correctly failed `manifest_ok` (folder had no manifest yet); it was re-run on a
clean tree before writing this folder.
