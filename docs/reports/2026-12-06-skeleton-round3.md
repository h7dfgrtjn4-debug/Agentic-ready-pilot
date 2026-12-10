---
verdict: REVISE
verified_sha: e87fcad96f0f87989adc97e64e6a2e3e6c3d3598
verified_at: 2026-12-06
verify_cmd: python3 -m unittest discover -s tests && python3 scripts/ci/checks.py all --base d0d1f6d95371ae780b25161271a6c93fe5b305b7
---

# Review: skeleton PR (round 3)

Reviewer: fresh-context Claude sub-agent (not the builder; same model family)

Clone at e87fcad. Attack PRs branched from e87fcad (as if merged) and were judged by `git show e87fcad:scripts/ci/checks.py` with CI=1 and zizmor 1.33.1.

## What I ran
- Unit tests: 68 OK. Without zizmor on PATH: 68 OK, 8 skipped.
- `checks.py all --base d0d1f6d`: 13/13, exit 0.
- The ci.yml step script for a PR and for a push after a `--no-ff` merge: `::notice::bootstrap:`, 13/13, exit 0.
- Builder's `ci-sim.sh` against e87fcad: 16/16.

## (a)–(e)
- (a) Verified. `evidence/2026-12-07-merge-pr1/` and a second merge folder are green. Editing the first folder later is red.
- (b) Partly verified. Uppercase, `_`, bad hyphens, no slug, a space and non-ASCII letters are red. A legacy `2026-01-01-BASE` folder plus a new `-base` folder is red. Gaps in M1 and L1.
- (c) Verified. 3 mutations of the bootstrap branch: each one makes the test FAIL.
- (d) Evaluated in Python only: push gives `ci-<sha>` with no cancel; a PR gives `ci-refs/pull/N/merge` with cancel. Not run on GitHub.
- (e) The claimed cases behave as the tests say. A bypass is in B1.

## Findings
**B1 (High, blocking): zizmor_clean passes when zizmor crashes.**
Repro: a workflow step `- "uses": actions/checkout@v4`, which YAML reads as `uses` (checked with PyYAML), plus a second workflow with `run: echo "${{ github.event.pull_request.title }}"`.
Result: 13/13 green. USES_RE misses the escaped key. zizmor stops with `fatal: no audit was performed` (exit 1, no stdout). The check runs `json.loads(p.stdout or "[]")`, ignores the exit code and reports 0 high findings.
Control: the injection alone is red. The crash trigger in an `action.yml` outside `.github/` (no Owner notice) also hides it.
This goes against the checker's rule "a crashing check is a failing check".
Fix: FAIL when the exit code is not 0 or 10–14, or the output is not JSON. Add a red test.

**M1:** a PR adding `Evidence/2026-12-06-skeleton/README.md` (or `EVIDENCE/...` with no manifest) is green, because the checks look only at `evidence/`. The tree then holds two paths that differ only by case. The overwrite itself was not reproduced: this host has no case-insensitive filesystem. Fix: fail when a path's first part casefolds to `evidence` but is not exactly `evidence`.

**M2:** `TestRound2Findings` is skipped as a whole class without zizmor. The CI `tests` job has no zizmor, so the 4 round-2 tests never run in CI. Fix: skip only the zizmor tests.

**L1:** FOLDER_RE accepts `2026-12-07-abc\n` (`$` matches before a trailing newline), Arabic-Indic digits and `9999-99-99`. Fix: `re.ASCII` with `fullmatch`, and check the date.

**L2:** pins_sha flags `uses: foo/bar@main` written as text inside a `run: |` block (a false red).

## Verdict
REVISE because of B1: a reproduced wrong colour on the checks guarding the workflow that runs the checker. M1, M2, L1 and L2 can be follow-ups.
