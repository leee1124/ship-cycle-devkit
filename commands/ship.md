---
description: Jump straight to the sc-ship stage (docs + verify + PR + cleanup) when the required upstream gates are green. Refuses to ship if any required gate is unmet.
disable-model-invocation: true
allowed-tools: Bash Read
---

Fast-forward the active ship-cycle run to its ship stage.

!`slug="$(git branch --show-current | tr '/' '-')"; if [ -z "$slug" ]; then echo "NO_BRANCH"; else cat ".claude/ship-cycle/$slug.json" 2>/dev/null || echo "NO_STATE"; fi`

If the output is `NO_BRANCH` (detached HEAD): ship-cycle state is keyed by branch — report there is no run
to ship and stop. If it is `NO_STATE` (no file for the current branch): report there is no active run to
ship and stop.

If `stage` is `parked`, refuse: a parked cycle resumes through `/resume` (and its reconcile) first.

**Design-only route** (`route.kind` is `"design-only"`): the required gates are G1 and G2/G3 `pass`, and G4–G9
`n/a: route — design-only route`. Then invoke `sc-ship`, which runs the document sign-off instead of a PR
(G10 where the docs live, G11 claim map, G12 the user's acceptance in their words, G13 keeping a docs branch)
— `${CLAUDE_PLUGIN_ROOT}/docs/design-only-route.md`. The rest of this check is for the code route.

**Gate check before shipping** — the ship stage must not run on an unfinished cycle. From `gates`, verify
the required upstream gates are `pass`: **G1** (agreed criteria), **G2/G3** (design + critic), **G4**
(failing tests / Red), **G5/G6/G7/G7b** (build + coverage + artifact + boot smoke where required), **G8**
(review: 0 Critical/High), **G9** (QA: no new defects).

- A **conditional gate that is legitimately N/A** counts as satisfied even though it shows `—`, not `pass`:
  **G7** when no artifact ships, **G7b** when the nature declares no `bootCheck`. Treat these as met.
- A gate recorded as **`"n/a: <reason>"`** — the form the orchestrator writes when a stage plainly had
  nothing to do on this change (§ship-cycle — Pipeline), e.g. `G4` on a copy fix verified by execution —
  also counts as satisfied. A bare `—` does not: that is a stage never reached, which is the case this
  check exists to catch.
- If **any** required gate is missing or genuinely not `pass` (a `fail`, or `—` on a gate that *does*
  apply): report exactly which gates are unmet and refuse to ship — point back to the stage that owns each
  failing gate (e.g. G8 → `sc-review`). Do **not** skip a gate, and never open a PR when a required gate is
  unmet (§core 1).
- If **all** required gates pass: invoke the `sc-ship` skill to run stage 7 — G10 (docs match the change),
  G11 (every claim mapped to evidence), G12 (build/test/review/QA green + clean merge + `Closes`/`Refs`
  tokens; base = overlay `vcs.defaultBase`, or the target branch of a port, `${CLAUDE_PLUGIN_ROOT}/docs/pr-sets.md`), then G13 cleanup (delete branch local+remote, remove the
  worktree if present — link sweep first, never a recursive delete through a linked dep store — sync base).
  G13 **emits the cost readout before it deletes anything** (not a pass condition, but the worktree removal
  destroys the state file it reads — see sc-ship Cleanup).
