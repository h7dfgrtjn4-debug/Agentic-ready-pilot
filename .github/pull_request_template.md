## Contract
Linked handoff contract / objective:

## Head SHA checked
`<40-char SHA>`

## Checks (CI run link on this SHA)
- [ ] CI green on the head SHA: <link>
- [ ] Each new check shown red on a known-bad input: <link>
- [ ] Evidence folder added (new folder only, relative MANIFEST.sha256): `evidence/...`

## Protected paths
- [ ] This PR does not touch `scripts/ci/` or `.github/`
- [ ] It does, and the Owner approved that explicitly in this PR

## Merge gate A (Owner)
- [ ] CI green on the head SHA
- [ ] Reviewer verdict PASS / PASS WITH FOLLOW-UPS on the same SHA: <link>
- [ ] Merge recorded in a new folder `evidence/<date>-merge-pr<N>/merge.md`
- [ ] Merge commit or rebase (no squash)
