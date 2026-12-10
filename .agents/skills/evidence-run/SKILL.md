---
name: evidence-run
description: Record the evidence of a check, test or review run in this repo as an append-only folder with a relative-path manifest. Use whenever a result will be cited in a PR, verdict or report.
---

# Record an evidence run

1. Note the SHA you are about to check: `git rev-parse HEAD`.
2. Create a new folder. Never reuse or edit an existing one:
   `mkdir evidence/$(date +%F)-<short-slug>`
3. Run the commands and keep their raw output, for example:
   `python3 scripts/ci/checks.py all --base origin/main > evidence/<folder>/checks.log 2>&1; echo "exit=$?" >> evidence/<folder>/checks.log`
4. Write `evidence/<folder>/README.md` with: what was checked, the SHA,
   the exact commands, the result, and anything that did not run.
5. Write the manifest from inside the folder so paths are relative:
   `cd evidence/<folder> && sha256sum $(ls | grep -v MANIFEST.sha256) > MANIFEST.sha256`
6. Verify: `sha256sum -c MANIFEST.sha256` prints OK for every file.
7. Commit the folder in the same PR as the work it proves.

To correct an earlier run, add a new folder that names the old one and says
what was wrong. Do not touch the old folder: CI turns red if you do.

Never put tokens, passwords, keys or personal data in evidence.
