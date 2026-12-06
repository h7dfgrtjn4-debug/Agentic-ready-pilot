#!/usr/bin/env bash
# Vertical slice of the agentic-ready pilot, end to end, in a throwaway clone.
# REAL: the code, the base-commit checker, the workflow's own shell step, the reviewer
#       verdicts (fresh-context reviewers, verbatim reports), the KR audit.
# SIMULATED (labelled): GitHub Actions (the workflow step runs locally with the env
#       GitHub would pass) and the Owner's merges (done only to show the flow).
# Usage: run-slice.sh <repo> <pr1-report> <pr1-head> <pr2-report> <pr2-head> <kr_report-ref>
set -u
SRC="$1"; R1="$2"; PR1_HEAD="$3"; R2="$4"; PR2_HEAD="$5"; KR_REF="$6"
W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
BOOT=d0d1f6d95371ae780b25161271a6c93fe5b305b7
git clone -q "$SRC" "$W/r"; cd "$W/r"
git config user.email slice@example.invalid; git config user.name "slice (SIMULATED owner)"
git show "$KR_REF:scripts/kr_report.py" > "$W/kr_report.py"
python3 - "$SRC/.github/workflows/ci.yml" > "$W/step.sh" <<'PY'
import sys
lines = open(sys.argv[1], encoding="utf-8").read().splitlines()
i = next(n for n, l in enumerate(lines) if "name: Run the checker from the base commit" in l)
j = next(n for n in range(i, len(lines)) if lines[n].strip() == "run: |")
ind = len(lines[j]) - len(lines[j].lstrip()) + 2
out = []
for l in lines[j + 1:]:
    if l.strip() and len(l) - len(l.lstrip()) < ind:
        break
    out.append(l[ind:])
print("\n".join(out))
PY
ci() {  # ci <label> <event> <base-or-before>
  mkdir -p "$W/rt"
  if [ "$2" = pull_request ]; then E="EVENT=pull_request PR_BASE=$3 PUSH_BEFORE="; else E="EVENT=push PR_BASE= PUSH_BEFORE=$3"; fi
  env -i PATH="$PATH" HOME="$W" RUNNER_TEMP="$W/rt" BOOTSTRAP_BASE="$BOOT" $E bash "$W/step.sh" > "$W/ci.out" 2>&1
  local rc=$?
  echo "  CI [$1] head=$(git rev-parse --short HEAD) base=${3:0:7} -> $([ $rc -eq 0 ] && echo GREEN || echo RED) (exit $rc)  [SIMULATED Actions]"
  grep -E '^\[FAIL\]|::notice::|::error::|not failing' "$W/ci.out" | sed 's/^/      /'
}
audit() {
  python3 "$W/kr_report.py" --since "$BOOT" --strict > "$W/kr.out" 2>&1; local rc=$?
  sed 's/^/      /' "$W/kr.out" | grep -vE '^\s*$'; echo "      audit exit=$rc"
}
records() {  # records <n> <head> <merged> <report-src> <report-dst>
  cp "$4" "$5"
  local d="evidence/2026-12-06-merge-pr$1" v; v="$(sed -n 's/^verdict: //p' "$4")"; mkdir -p "$d"
  printf -- '---\npr: %s\nhead_sha: %s\nci_run: SIMULATED-local-run\nci_status: %s\nverdict: %s\nverdict_report: %s\nmerged_sha: %s\nmerged_at: 2026-12-06\nmerged_by: SIMULATED-not-the-owner\n---\n\nSIMULATION RECORD from run-slice.sh. Not a real merge.\n' \
    "$1" "$2" "$6" "$v" "$5" "$3" > "$d/merge.md"
  (cd "$d" && sha256sum merge.md > MANIFEST.sha256)
  git add -A; git commit -q -m "Records for PR #$1 (SIMULATED)"
}

echo "== 1  PR-1 skeleton -> main (main has no checker yet: bootstrap)"
git checkout -q -b pr1 "$PR1_HEAD"; ci "PR-1" pull_request "$BOOT"
echo "== 2  Reviewer verdict on PR-1 head (real report)"; sed -n '2,3p' "$R1" | sed 's/^/      /'
echo "== 3  Gate A: CI green + PASS* on the same SHA -> Owner merges (SIMULATED), merge commit"
git checkout -q main; git merge -q --no-ff pr1 -m "Merge PR #1 skeleton (SIMULATED owner merge)"; M1=$(git rev-parse HEAD)
ci "push main after PR-1" push "$BOOT"
echo "== 4  Records for PR-1 (report + merge log) pushed to main"
records 1 "$PR1_HEAD" "$M1" "$R1" docs/reports/2026-12-06-pr1-skeleton.md green
ci "push main records PR-1" push "$M1"
echo "== 5  PR-2 kr_report -> main, judged by the checker on main"
git checkout -q -b pr2 "$PR2_HEAD"; ci "PR-2" pull_request "$(git rev-parse main)"
echo "== 6  Reviewer verdict on PR-2 head (real report)"; sed -n '2,3p' "$R2" | sed 's/^/      /'
V2="$(sed -n 's/^verdict: //p' "$R2")"
if [ "$V2" = "PASS" ] || [ "$V2" = "PASS WITH FOLLOW-UPS" ]; then echo "      gate A: may merge"; else echo "      gate A: verdict $V2 -> Owner must NOT merge PR-2"; fi
echo "== 7  Weekly audit on main (kr_report from $KR_REF)"; git checkout -q main; audit
echo "== 8  Negative A: Owner merges PR-2 anyway despite $V2 (SIMULATED gate violation)"
BEFORE=$(git rev-parse HEAD); git merge -q --no-ff pr2 -m "Merge PR #2 despite $V2 (SIMULATED violation)"; M2=$(git rev-parse HEAD)
ci "push main after PR-2" push "$BEFORE"
records 2 "$PR2_HEAD" "$M2" "$R2" docs/reports/2026-12-06-pr2-kr-report.md green
audit
echo "== 9  Negative B: PR-3 edits old evidence; CI red; merged anyway (SIMULATED violation)"
git checkout -q -b pr3 main; echo tampered >> evidence/2026-12-06-skeleton/README.md
git add -A; git commit -q -m "PR-3 edits old evidence"; ci "PR-3" pull_request "$(git rev-parse main)"
git checkout -q main; BEFORE=$(git rev-parse HEAD); git merge -q --no-ff pr3 -m "Merge PR #3 on RED CI (SIMULATED violation)"
ci "push main after PR-3" push "$BEFORE"; audit
