---
verdict: PASS WITH FOLLOW-UPS
verified_sha: 0c8e695394b15a534bad397efa94d1ca48de3fec
verified_at: 2026-12-06
verify_cmd: python3 -m unittest discover -s tests && python3 scripts/ci/checks.py all --base d0d1f6d95371ae780b25161271a6c93fe5b305b7
---

# Review: skeleton PR (round 5)

Reviewer: fresh-context Claude sub-agent (not the builder; same model family)

Each attack was a commit on top of 0c8e695, judged by `git show 0c8e695:scripts/ci/checks.py` with CI=1 and zizmor 1.33.1, as ci.yml runs it.

## Success predicates
78 unit tests OK. `checks.py all --base main` gives 13/13, exit 0.

## Round-4 fixes: all verified red
- B2: a BOM in a workflow (injection) or in `tools/act/action.yml`. pins_sha and zizmor (exit 1) are red.
- M3: `- name: >` then `uses: actions/checkout@v4` at the key's column. pins_sha and zizmor are red.
- L3: `- &k uses:`, `- *k :`, `? uses`, `!!str uses:` and `<<: *d`. pins_sha and zizmor are red.

## New findings (none blocking)
**F1 (Low):** pins_sha is green, but zizmor is red, so the run is red.
(a) A `uses:` value on the next line: `- uses:` then `actions/checkout@v4`.
(b) A line ending in a quoted `: |`: `steps: [{name: "a: |` then `b", uses: evil/act@main}]`.
Same class as M3/L3.

**F2 (Low, not checked on GitHub):** `x.YML` with an injection passes 13/13 because neither tool collects it. I don't know whether GitHub runs it.

**F3 (Medium, false red from L3):** a step reused through an anchor (`- &checkout` then `- *checkout`) fails pins_sha. zizmor is OK with it. GitHub has supported anchors since 2025-09-18 (changelog "Actions: YAML anchors and non-public workflow templates"). Suggest allowing a bare `- &name` or `- *name`.

**F4 (Low, false red from B2):** `--strict-collection` fails on any `action.yml` that is not an action (`docs/sample/action.yml` holding `name: x`). Without the flag, zizmor warns and exits 0.

**F5 (Low):** pins_sha scans the text inside `- |` block scalars.

## Also red
CRLF, UTF-16, a 3 MB workflow, `.yaml`, and a git-ignored workflow that was force-added.

## False-red check
A realistic two-job workflow passes 13/13. It has a matrix with include/exclude, `'**/*.py'` paths, `labels.*.name`, `'refs/tags/*'`, block scalars and value anchors.

## Verdict
PASS WITH FOLLOW-UPS. No attack I tried made a check guarding evidence/, the checker or the workflow pass when it should fail. F3 and F4 fail safe, on patterns this repo does not use.
