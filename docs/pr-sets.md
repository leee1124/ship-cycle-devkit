# When one piece of work needs more than one PR

Read this when a PR builds on another open PR (a stack, #180), or when the same fix is needed on more than one
long-lived branch (#179). Independent PRs that touch the same files are the sibling checks of `sc-ship` instead.

## Stacked PRs

Prefer independent PRs. Stack only when the upper change cannot build or be tested without the lower one.

- **Record the stack** in each cycle's state: `state.stack: { "below": <PR number or null>, "belowHead": "<sha this
  branch was cut from>" }`. Every time this branch is rebased onto, or merges, the branch below, set `belowHead` to that
  branch's new head; once this branch sits on the target base, set `below` to null.
- **PR body.** The first line names the PR below, the merge order, and which commits are this PR's own
  (`<belowHead>..HEAD`). Use the PR below's branch as the base where the host and its CI allow it, so the diff shows
  only this PR. With `vcs.defaultBase` as the base, say that the diff includes the PR below until it merges.
- **Merge bottom-up, one at a time.** An upper PR is not merged while the one below is open.
- **After each merge, move the next branch.** Fetch, then
  `git rebase --onto <remote>/<base> <belowHead> <branch>`: only its own commits move. A squash or rebase merge gives the
  lower commits new shas, so a plain rebase or a merge of the base can bring them back as duplicates or conflicts.
  Check that the diff against the base is only this PR's change, and that the PR's base is the target branch.
- A rebased branch is a new head: compare tree identity (§state-file.md), re-run what it invalidates, and wait for CI on
  that head. A rewritten branch needs a force push: `--force-with-lease`, only on this cycle's own branch.
- **Before deleting a merged branch (G13), look for open PRs whose base is that branch.** Deleting it can close them.
  Retarget each to the merged PR's base, then delete; moving its commits is that PR's own cycle's work, so tell its
  owner. If you cannot list or retarget them, keep the branch and report it: that is a warning, and G13 still passes.

## The same fix on several long-lived branches

Overlay `vcs.maintainedBranches` lists long-lived branches, besides `vcs.defaultBase`, that may need a fix too (a
store release branch, a supported older version).

- **G1 asks once which of them need this change**, the default being none of them, and says why it asks. Record every
  listed branch in `state.targets` with `needed` true or false.
- The cycle runs in full against `vcs.defaultBase`. When the project fixes the release branch first and merges it back,
  follow that and record it.
- **Each port is its own small cycle**: a branch cut from the target, its own state file from PREFLIGHT on that
  target, the original's `criteria` copied so that G11 maps them on this base, G1 to G4 `n/a: port of #<N>`,
  the change applied with `git cherry-pick -x`. Its G5 to G13 run as usual with the target in place of
  `vcs.defaultBase` everywhere: merge probe, sibling guards, tree identity, release checklist, manual gate, merge
  authority. So it is still tracked after the original cycle's state is gone.
- **A port is verified on its own base.** A green default branch proves nothing about the other one. A conflict
  resolved by hand, or a diff that differs from the original beyond context lines, gets a full review; an identical diff
  gets the review its size and risk call for (`${CLAUDE_PLUGIN_ROOT}/docs/review-routing.md`).
- The body names the original PR. `sc-ship` writes the port's PR number to `targets[].pr` in the original cycle.
- **The original cycle is not complete while a needed target has no PR.** Check it before any G13 teardown. Open the
  port first, or the user drops the target in their own words, recorded in its `reason`.
- A maintained branch counts as protected: never commit to it directly and never delete it.
