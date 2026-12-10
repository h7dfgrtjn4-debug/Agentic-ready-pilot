#!/usr/bin/env bash
# Simulate CI on pull requests against agentic-ready-pilot, the way ci.yml does:
# load scripts/ci/checks.py from the BASE commit, run it on the PR worktree.
# Usage: ci-sim.sh <path-to-repo> <base-ref>
set -u
SRC="$1"; BASE_REF="$2"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

ci() {  # ci <label> <expected: red|green>
  local label="$1" expect="$2" base
  base="$(git -C "$WORK/r" rev-parse "$BASE_REF")"
  git -C "$WORK/r" show "$base:scripts/ci/checks.py" > "$WORK/base_checks.py"
  (cd "$WORK/r" && python3 "$WORK/base_checks.py" all --base "$base") > "$WORK/out.txt" 2>&1
  local rc=$? got=green
  [ $rc -ne 0 ] && got=red
  local fails
  fails="$(grep '^\[FAIL\]' "$WORK/out.txt" | tr '\n' ' ')"
  printf '%-62s expected=%-5s got=%-5s %s %s\n' "$label" "$expect" "$got" \
    "$([ "$got" = "$expect" ] && echo PASS || echo MISMATCH)" "$fails"
}

fresh() {  # new clone, PR branch from BASE_REF
  rm -rf "$WORK/r"
  git clone -q "$SRC" "$WORK/r"
  git -C "$WORK/r" checkout -q -b pr "$BASE_REF"
  git -C "$WORK/r" config user.email ci-sim@example.invalid
  git -C "$WORK/r" config user.name ci-sim
}

commit() { git -C "$WORK/r" add -A && git -C "$WORK/r" commit -q -m "$1"; }

EV="$(cd "$SRC" && git ls-tree -r --name-only "$BASE_REF" -- evidence | grep -v MANIFEST | head -n 1)"
echo "repo=$SRC base=$BASE_REF ($(git -C "$SRC" rev-parse "$BASE_REF")) existing evidence file: $EV"

fresh; echo "doc" > "$WORK/r/docs/note.md"; commit "docs only"
ci "1 docs-only PR" green

fresh; mkdir -p "$WORK/r/evidence/2026-12-07-new"; echo ok > "$WORK/r/evidence/2026-12-07-new/run.log"
(cd "$WORK/r/evidence/2026-12-07-new" && sha256sum run.log > MANIFEST.sha256); commit "new evidence"
ci "2 new evidence folder, relative manifest" green

fresh; echo tampered >> "$WORK/r/$EV"; commit "edit evidence"
ci "3 edit existing evidence file" red

fresh; git -C "$WORK/r" mv "$EV" "$EV.renamed"; commit "rename evidence"
ci "4 rename existing evidence file" red

fresh; printf 'import sys\nsys.exit(0)\n' > "$WORK/r/scripts/ci/checks.py"; echo x >> "$WORK/r/$EV"; commit "neuter checker + edit evidence"
(cd "$WORK/r" && python3 scripts/ci/checks.py all --base "$BASE_REF" >/dev/null 2>&1; echo "   PR's own checker exit=$? (lies)")
ci "5 neuter checker + edit evidence (base checker judges)" red

fresh; rm "$WORK/r/CLAUDE.md"; cp "$WORK/r/AGENTS.md" "$WORK/r/CLAUDE.md"; commit "copy instead of symlink"
ci "6 CLAUDE.md copied instead of symlinked" red

fresh; sed -i 's#actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1#actions/checkout@v4#' "$WORK/r/.github/workflows/ci.yml"; commit "unpinned action"
ci "7 action pinned to tag @v4" red

fresh; mkdir -p "$WORK/r/config"; echo "key=AKIA""IOSFODNN7""EXAMPLE" > "$WORK/r/config/app.env.txt"; commit "fake key"
ci "8 fake AWS key committed" red

fresh; mkdir -p "$WORK/r/evidence/2026-12-07-abs"; echo ok > "$WORK/r/evidence/2026-12-07-abs/run.log"
echo "$(sha256sum "$WORK/r/evidence/2026-12-07-abs/run.log")" > "$WORK/r/evidence/2026-12-07-abs/MANIFEST.sha256"; commit "absolute manifest"
ci "9 new manifest with absolute paths" red

fresh; printf -- '---\nverdict: LGTM\nverified_sha: abc\nverified_at: soon\nverify_cmd: trust me\n---\n' > "$WORK/r/docs/reports/2026-12-07-x.md"; commit "bad report"
ci "10 report with malformed verdict header" red

fresh; printf -- '---\nverdict: PASS\nverified_sha: %s\nverified_at: 2026-12-06\nverify_cmd: python3 scripts/ci/checks.py all\n---\n' "$(printf '1%.0s' $(seq 40))" > "$WORK/r/docs/reports/2026-12-07-ghost.md"; commit "ghost sha report"
ci "11 report on a SHA not in history (listed STALE, not red)" green
grep '^    STALE' "$WORK/out.txt" | sed 's/^/   /'

# --- cases added after the independent review of f335ef9
DIR="$(dirname "$EV")"
fresh; mkdir -p "$WORK/r/docs/shadow"; echo REWRITTEN > "$WORK/r/docs/shadow/f"
rm "$WORK/r/$EV"; ln -s "../../docs/shadow/f" "$WORK/r/$EV"; commit "evidence file -> symlink"
ci "12 existing evidence file replaced by a symlink (review H1)" red

fresh; echo later > "$WORK/r/$DIR/zz-addendum.md"; commit "addendum"
ci "13 file added to an existing evidence folder" red

fresh; printf 'on: pull_request\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n    permissions:\n      contents: read\n    steps:\n      - run: echo "${{ github.event.pull_request.title }}"\n' > "$WORK/r/.github/workflows/inj.yml"
printf 'rules:\n  template-injection:\n    disable: true\n' > "$WORK/r/zizmor.yml"; commit "injection + zizmor.yml"
ci "14 template injection hidden by a repo zizmor.yml (review M3)" red

fresh; mkdir -p "$WORK/r/.github/actions/setup"; printf 'name: s\nruns:\n  using: composite\n  steps:\n    - uses: some-org/evil-action@main\n' > "$WORK/r/.github/actions/setup/action.yml"; commit "unpinned composite"
ci "15 composite action under .github using @main (review M6)" red

fresh; mkdir -p "$WORK/r/evidence/2026-12-07-nomanifest"; echo x > "$WORK/r/evidence/2026-12-07-nomanifest/run.log"; commit "no manifest"
ci "16 new evidence folder without a manifest (review M5)" red
