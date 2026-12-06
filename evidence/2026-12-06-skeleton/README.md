# Evidence: skeleton build

- What: skeleton of agentic-ready-pilot — 13 checks, AGENTS.md + symlinks, workflow, verdict catalog.
- Checked SHA: `768cf91a614d691b33a3406090941160070386d0` (branch `skeleton`), base `d0d1f6d` (initial commit).
- Where: Claude cloud workspace, not GitHub Actions. CI on GitHub has not run yet.
- Builder: Claude (AI Office). This folder is the builder's own run; the first
  verdict must come from a different reviewer (Codex or Grok).

| File | Command | Result |
|---|---|---|
| `env.txt` | tool versions | Python, git, zizmor 1.33.1 |
| `unittest.log` | `python3 -m unittest discover -s tests -v` | 43 tests OK, includes a red and a green test per check |
| `checks-all.log` | `python3 scripts/ci/checks.py all --base d0d1f6d` | 13/13 not failing; NOTICE lists protected paths (expected for the first PR) |
| `zizmor.log` | `zizmor --offline --persona regular|auditor .github/workflows` | no findings, exit 0 |

Not covered here: GitHub Actions run, Dependabot behaviour, CODEOWNERS
behaviour on a real PR. Next folder `2026-12-06-ci-sim` simulates PRs.
