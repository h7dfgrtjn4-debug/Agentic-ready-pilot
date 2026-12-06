---
verdict: REVISE
verified_sha: f4b947e7c6f2570fe73b04ffdb021b5da8556f93
verified_at: 2026-12-06
verify_cmd: python3 -m unittest discover -s tests && python3 scripts/ci/checks.py all --base d0d1f6d95371ae780b25161271a6c93fe5b305b7
---

# Review: skeleton PR (round 4)

Reviewer: fresh-context Claude sub-agent (not the builder; same model family)

Clone at f4b947e. Each attack was a branch off f4b947e (as if merged), judged by `git show f4b947e:scripts/ci/checks.py`, CI=1, zizmor 1.33.1.

## What I ran
- Unit tests: 74 OK. Without zizmor on PATH: 74 OK, 5 skipped.
- `checks.py all --base main` (main = d0d1f6d): 13/13, exit 0.
- The ci.yml step script for this PR: `::notice::bootstrap:`, 13/13, exit 0.
- Claims: B1 verified (pins_sha and zizmor_clean both red). M1 verified (`Evidence/` and `EVIDENCE/` are red). M2 verified (5 zizmor-only skips; the tests job installs zizmor). L1 verified (a trailing `\n`, `2026-02-30` and Arabic-Indic digits are red). L2 verified by the tests, but see M3.

## Findings
**B2 (High, blocking): zizmor skips a file it cannot load, and zizmor_clean stays OK.**
Repro: add `.github/workflows/bom.yml` that starts with a UTF-8 BOM (`\xef\xbb\xbf`) and holds `on: pull_request_target` plus `run: echo "${{ github.event.pull_request.title }}"`. Result: 13/13 green. zizmor logs `WARN failed to parse input ... more than one document` and exits 0, because ci.yml is still audited. Control: the same file without the BOM is red (dangerous-triggers and template-injection, both High). A BOM in `tools/act/action.yml` (a composite action with an injection) is also green, and it raises no protected-path notice. The checker never passes `--strict-collection`. GitHub ignores a BOM in workflows: a GitHub staff member said so on the community thread "UTF-8 BOM character breaks workflow parser". I did not run this on GitHub.
Fix: add `--strict-collection`. I checked it: the BOM case exits 1 and the repo still exits 0. Add a red test.

**M3 (Medium): the L2 fix hides real `uses:` keys from pins_sha (a regression).**
Repro: the step below parses as `{name: "checkout\n", uses: actions/checkout@v4}` in PyYAML. pins_sha is green at f4b947e and red at e87fcad. The checker skips any line indented more than the `- name: >` line, but YAML ends the scalar at the key's column (8).
```
      - name: >
          checkout
        uses: actions/checkout@v4
```
zizmor flags it (unpinned-uses, High). With B2's BOM added, `uses: evil/action@main` is 13/13 green.
Fix: measure block-scalar indent from the key's column, or from the first content line.

**L3:** pins_sha also misses `- &k uses: ...`, `- *k : evil/action@main`, `? uses` / `: x` and `!!str uses: x` (all checked with PyYAML). zizmor catches each one (a finding or a crash), so they get through only together with B2.

## Verdict
REVISE because of B2: a reproduced wrong colour on zizmor_clean, which guards the workflow. Fix M3 with it; L3 can follow.
