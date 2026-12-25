# Agent instructions — agentic-ready-pilot

This is the only instruction file. `CLAUDE.md` and
`.github/copilot-instructions.md` are symlinks to it. Edit this file only.
Budget: 6,144 bytes (CI check `size_budget`).

## Purpose
Pilot repo for four patterns: one instruction file, append-only evidence,
verdicts bound to a SHA, hardened GitHub Actions. Owner: Yacht.
Group rules live in the AI Office HQ brief (`claude/00-HQ-OPERATING-BRIEF.md`
in the AI Office project); this file is the repo-level subset.

## Roles (full cards and prompts: `docs/ROLES.md`)
| Role | Who | Does |
|---|---|---|
| Owner | Yacht | Approves, merges, pushes records. Nobody else merges. |
| Supervisor | ChatGPT | Writes handoff contracts; keeps the queue. |
| Builder | Codex | Branch + PR from a contract. Never reviews own work. |
| Reviewer | Claude, fresh context | Verdict on the head SHA. Claude-built work goes to Grok or Codex. |
| Independent QA | Grok | Weekly audit; checks every merge has a log. |
Two REVISE verdicts on one PR = stop; the Owner decides what happens next.

## Merge gate A (no ruleset on this plan, so it is a process)
1. CI red on the PR head SHA = verdict REVISE. Stop reading.
2. Owner merges only when CI is green AND the reviewer gave PASS or
   PASS WITH FOLLOW-UPS on that same head SHA.
3. Every merge adds a new folder `evidence/<YYYY-MM-DD>-merge-pr<N>/` with
   `merge.md` in the format of `docs/MERGE-LOG.md`, plus a manifest.
4. Weekly, Independent QA runs `python3 scripts/kr_report.py --since <pilot
   start> --strict`; exit 1 = stop rule hit (red merge, changed evidence).
5. A PR that touches `scripts/ci/` or `.github/` needs explicit Owner approval
   in the PR, because CI runs from the PR's workflow file.
6. Use merge commits only. Squash and rebase rewrite SHAs, so verified SHAs
   drop out of history and reports show as STALE.

## Surfaces
| Surface | Paths | Rule |
|---|---|---|
| Locked | existing files under `evidence/`; `scripts/ci/` and `.github/` without Owner approval | Do not change. |
| Append-only | `evidence/<new folder>/` | Add new folders only. |
| Editable | everything else, inside the contract's scope | Branch + PR. |
| Human-controlled | merge, repo settings, secrets, plan upgrades, publishing, contacting people, deleting data | Stop and ask the Owner. |

## Evidence
- One folder per run: `evidence/<YYYY-MM-DD>-<slug>/`, slug lowercase
  `a-z0-9-` (CI rejects other names and case-only clashes).
- Include the commands, their raw output and the SHA they ran on.
- Add `MANIFEST.sha256` with paths relative to the folder
  (`cd` into it, then `sha256sum <files> > MANIFEST.sha256`).
- Never edit, delete, rename or symlink an existing evidence file, and never
  add files to an existing folder. To correct one, add a new folder that says
  what was wrong. Symlinks under `evidence/` are rejected.
- Every new folder needs a manifest that lists every file in it.
- No secrets, tokens or personal data in evidence.
Skill: `skill:evidence-run` gives the exact steps.

## Verdicts and reports
Reports live in `docs/reports/` and start with this header
(see `docs/VERDICTS.md`):
```
---
verdict: PASS | PASS WITH FOLLOW-UPS | REVISE | BLOCKED | STALE
verified_sha: <40-char SHA that was actually checked>
verified_at: <YYYY-MM-DD>
verify_cmd: <command that reproduces the check>
---
```
Never back-fill a SHA you did not check. Old reports become STALE; do not
re-label them PASS without re-running `verify_cmd`.

## Checks (all in `scripts/ci/checks.py`, run from the base commit in CI)
`symlinks_ok` · `size_budget` · `no_phantom_skills` · `evidence_append_only` ·
`manifest_ok` · `manifest_relative` · `checker_from_base` · `verdict_header` ·
`stale_flag` · `stale_sha` · `pins_sha` · `zizmor_clean` · `secret_scan`

Run locally before a PR:
```
python3 -m unittest discover -s tests
python3 scripts/ci/checks.py all --base origin/main
```
Every new check needs a test that is red on a known-bad input and green on
a good one. A check never shown red does not count.

## Skills
Name a repo skill as `skill:<name>`; it must exist at
`.agents/skills/<name>/SKILL.md` (check `no_phantom_skills`).
Present: `skill:evidence-run`.

## Done means
The success predicate of the handoff contract holds and every listed check
passes on the delivered head SHA, with links. "Should work", a status
report, or checks run on another SHA is not done.

## Report format
STATUS / EVIDENCE (commands + output + SHA) / CHECKS / RISKS / BLOCKERS /
NEXT / OWNER APPROVAL NEEDED
