# Roles — agentic-ready pilot

One page per role: what it takes in, what it hands over (as files, never only in
chat), what it may and must not do, when it is done, and when it stops and asks.
Group-wide structure: AI Office HQ brief §2. This file is the repo-level version.

Two rules sit above every role:

1. **Nobody checks their own work, and the checker is from another model family.**
   Codex builds → Claude reviews. Claude builds → Grok or Codex reviews. A review by
   the same family counts as a second opinion, not as the verdict (pilot lesson:
   five same-family rounds kept finding real holes in Claude-built code).
2. **Two REVISE verdicts on the same PR = stop.** The builder does not start a third
   round. The Owner decides: one more round, narrower scope, or park the PR.

## Who does what (pilot)

| Activity | Owner | Supervisor | Builder | Reviewer | Independent QA |
|---|---|---|---|---|---|
| Approve a contract | **A** | R | C | C | — |
| Write the contract | A | **R** | C | C | — |
| Branch, code, tests, evidence folder | — | I | **R** | — | — |
| CI on the PR head | — | — | R (makes it green) | reads | reads |
| Verdict report on the head SHA | I | I | — | **R** | C |
| Approve a PR that touches `scripts/ci/` or `.github/` | **R** | I | asks | flags | — |
| Merge (merge commit only) | **R** | I | — | — | — |
| Records commit (report + merge log) | **A**, pushes | I | R (prepares) | — | — |
| Weekly audit (`kr_report.py --strict`) | I | I | — | — | **R** |
| Go / no-go (was due 2026-12-23; the Owner sets the new date) | **R** | C | — | C | C |

R = does it · A = approves · C = consulted · I = informed

## Owner — Yacht
- **Purpose:** decides. The only person who merges, pushes to `main`, changes
  settings, spends money or contacts anyone outside.
- **Inputs:** a PR with a green CI link and a reviewer report on the same head SHA.
- **Outputs:** the merge; the records commit pushed to `main`; decisions written in
  the PR or the plan, with date and time.
- **Must not:** merge on red CI, merge without a PASS / PASS WITH FOLLOW-UPS on the
  same SHA, squash or rebase.
- **Escalates:** never; decides or parks.
- **Target:** a merge decision in under 5 minutes, read from the PR page alone
  (not yet measured).

## Supervisor — ChatGPT ("เจริญ")
- **Purpose:** turns the Owner's goal into handoff contracts and keeps the queue
  (max 5 workers).
- **Inputs:** Owner goals, the PRD, open PRs and their verdicts.
- **Outputs:** contracts in the `02-HANDOFF-CONTRACT.md` format (objective, success
  predicate, does-not-count, named checks, surfaces, retry cap); a queue status.
- **Must not:** write code, give verdicts, merge.
- **Done when:** every active PR has a contract the Owner approved.
- **Escalates:** a contract that needs a human-controlled action, or a PR at its
  retry cap.

## Builder — Codex
- **Purpose:** makes the success predicate true on a branch.
- **Inputs:** an approved contract; `AGENTS.md`; the base branch.
- **Outputs:** a PR whose head SHA has green CI; a new `evidence/<date>-<slug>/`
  folder with the commands, raw output, SHA and a relative manifest; for every new
  check, one run red on a known-bad input and one green.
- **May:** edit inside the contract's editable surface; add evidence folders.
- **Must not:** edit existing evidence; touch `scripts/ci/` or `.github/` without the
  Owner's written approval in the PR; review or set a verdict on its own work;
  commit the reviewer's report into the PR (it moves the head off `verified_sha`).
- **Done when:** the success predicate holds and every named check passes on the
  head SHA, with links. Then it stops changing the branch.
- **Escalates:** a missing precondition, a check that fails twice, scope growth,
  any human-controlled step.

## Reviewer — Claude (fresh context; another family for Claude-built work)
- **Purpose:** an independent verdict on one named SHA.
- **Inputs:** the contract, the PR head SHA, its CI link. Not the builder's chat.
- **Outputs:** one report file in `docs/VERDICTS.md` format (header with `verdict`,
  `verified_sha`, `verified_at`, `verify_cmd`), handed to the Owner, not pushed.
- **Method:** CI red → REVISE without reading further. Otherwise run the contract's
  checks yourself on that SHA, using the checker from the base commit as CI does,
  then try to break it within a bounded effort.
- **Must not:** block without a reproduction; review a SHA other than the head;
  review work it built.
- **Done when:** the report names every failing check with a reproduction, a narrower
  scope and acceptance criteria, or says PASS.

## Independent QA — Grok
- **Purpose:** proves the pilot numbers are true, separately from the reviewer.
- **Inputs:** `main`, the merge logs, the CI run links, GitHub issues labelled
  `false-positive`.
- **Outputs:** a weekly `evidence/<date>-weekly-audit/` folder with the output of
  `python3 scripts/kr_report.py --since d0d1f6d --false-positives <N> --strict`, and
  a check that every merge on `main`
  (`git log --first-parent --merges main`) has a merge log, because `kr_report`
  cannot see a merge that has no log.
- **Also:** opens each `ci_run` link and confirms it was green on `head_sha`
  (`kr_report` trusts `ci_status` as written).
- **Must not:** fix what it finds; it reports.
- **Escalates:** audit exit 1 (a stop rule) the same day.

## Not roles in this pilot
- **Copilot:** an editor assistant inside a builder's branch. It reads `AGENTS.md`
  through the symlink. It is not a reviewer.
- **Jarvis / Hermes / Lovable / Gemini:** not used in this repo during the pilot.

## Prompts (paste as the first message; the contract follows)

**Builder (Codex)**
```
You are the builder for agentic-ready-pilot. Read AGENTS.md first.
Work only on the branch named in the contract below. Make its success predicate true,
then stop. Put commands, raw output and the head SHA in a new
evidence/<YYYY-MM-DD>-<slug>/ folder with a relative MANIFEST.sha256. Show every new
check red on a known-bad input and green on a good one. Never edit
existing evidence. Do not edit scripts/ci/ or .github/ unless the Owner approved it
in the PR. Do not review your own work. Report: STATUS / EVIDENCE / CHECKS / RISKS / BLOCKERS / NEXT /
OWNER APPROVAL NEEDED.
<contract>
```

**Reviewer (Claude, fresh context)**
```
You are the reviewer for agentic-ready-pilot. You did not build this. Review only
head SHA <sha> of PR <n> against the contract below. If CI on that SHA is red, the
verdict is REVISE; stop. Otherwise run each named check yourself, loading
scripts/ci/checks.py from the base commit as .github/workflows/ci.yml does, then try
to break it within about 15 tool calls. Block only on a reproduced failure of the
success predicate or a wrong colour on a check. Write one report in the
docs/VERDICTS.md format with verified_sha <sha>. Do not commit it.
<contract>
```

**Independent QA (Grok)**
```
You are independent QA for agentic-ready-pilot. On main at <sha>, run
python3 scripts/kr_report.py --since d0d1f6d --false-positives <N> --strict
and save the output in a new evidence/<YYYY-MM-DD>-weekly-audit/ folder with a
relative MANIFEST.sha256. List every merge commit
(git log --first-parent --merges main) and confirm each has
evidence/<date>-merge-pr<N>/merge.md. Open each ci_run link and confirm it was green
on head_sha. Report each mismatch with the command that shows it. Do not fix anything.
```
