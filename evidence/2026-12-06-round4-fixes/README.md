# Evidence: round-4 fixes (review verdict REVISE on f4b947e)

- Checked SHA: `cef544e3432a1b7686366bbf7604b1f205c6c098` (branch `skeleton`).
- Reviewer report (verbatim): `docs/reports/2026-12-06-skeleton-round4.md`.
- Where: Claude cloud workspace, not GitHub Actions.

| Finding | Fix | Proof |
|---|---|---|
| B2 High: a workflow starting with a UTF-8 BOM was skipped by zizmor with only a warning → 13/13 green | `--strict-collection`; pins_sha rejects a BOM | `b2-m3-before-after.log`; `test_unparseable_workflow_is_red`, `test_bom_in_workflow_is_red` |
| M3 Medium (regression from round-3 L2): `- name: >` folded scalar hid a real `uses:` key | block scalar ends at the key's column, as in YAML | `test_folded_name_does_not_hide_uses`; same log |
| L3: anchors, aliases, tags, `? ` keys, `<<:` | rejected in workflow key positions | `test_anchor_alias_tag_and_complex_keys_are_red` |

Note: pins_sha is a regex over YAML and keeps losing to new YAML spellings
(rounds 3 and 4). zizmor with `--strict-collection` is the real parser and is
now the net: a file it cannot parse fails the run.
