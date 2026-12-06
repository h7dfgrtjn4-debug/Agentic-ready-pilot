# Evidence: round-3 fixes (review verdict REVISE on e87fcad)

- Checked SHA: `8f6213b58a3877015764fe2ec76676e1c2ff2748` (branch `skeleton`).
- Where: Claude cloud workspace, not GitHub Actions.
- Reviewer report (verbatim): `docs/reports/2026-12-06-skeleton-round3.md` — first
  real report in the repo; verdict REVISE, verified_sha e87fcad.

| Finding | Fix in 8f6213b | Proof |
|---|---|---|
| B1 High: escaped YAML key `"u\x73es"` crashes zizmor; crash read as 0 findings; pins_sha missed the key | zizmor exit code must be 0 or 10–14 and stdout a JSON list; pins_sha rejects escaped keys | `b1-before-after.log` (green at e87fcad → red at 8f6213b); `test_zizmor_crash_is_red`, `test_escaped_yaml_key_is_red` |
| M1: top-level `Evidence/` shadows `evidence/` on case-insensitive disks | red when a top-level path casefolds to `evidence` | `test_evidence_shadow_dir_is_red` |
| M2: round-2 tests sat under the zizmor skip; tests job had no zizmor | decorator moved; tests job installs zizmor by hash | `unittest-no-zizmor.log`: 74 run, only 5 zizmor tests skipped |
| L1: folder regex allowed trailing newline, non-ASCII digits, date 9999-99-99 | `fullmatch` + `re.ASCII` + real date | `test_folder_name_trailing_newline_and_bad_date` |
| L2: `uses:` text inside `run: |` flagged | block scalars skipped | 2 tests |

| File | Result |
|---|---|
| `unittest.log` | 74 tests OK |
| `unittest-no-zizmor.log` | 74 run, OK, 5 skipped (zizmor-only tests) — what the GitHub tests job would see without zizmor |
| `checks-all.log` | 13/13 not failing |
| `zizmor.log` | no findings |
| `b1-before-after.log` | blocker reproduced on the old checker, red on the new one |
