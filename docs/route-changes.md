# Route changes

Part of the `ship-cycle` skill. Read it before a confirmed route changes or gives way.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
- **Growth only.** Once confirmed, a stage or lens can be added, never removed (the full set replacing
  `combined` is growth). Growth comes from: scope or
  nature growing (§Stage 0.4); a loop-back to sc-design — the user's choice at a loop cap, a wave-check /
  `BLOCKED` design defect (§sc-implement), or a G8 design flaw — which grows `sc-design` to `run` and tells
  the user; sc-tdd finding a contract in a routed skip.
  Re-show the user only the added rows, write them to `state.route`, log a `route` row. **A basis rise**
  — `state.size` above `basis.size`, a risk tag not in `basis.risk`, or a nature not in `basis.nature` —
  invalidates every skip: re-show those rows; each turns `run` unless the user re-confirms it against the
  new basis (which then updates `basis`). Every stage's "Route first" check makes this comparison before
  honouring a skip.
- **Growing a stage already passed.** When a grown stage's gate holds `n/a: route — …`, clear it to `—`
  with a `cleared` log row, move `stage` back to that stage, and let later gates clear as their evidence
  goes: G5–G9 by §Tree identity when the re-run changes the tree; G4 when a re-run design changes the
  criteria or the tests. A clear does not count against `loops`. G12 refuses an `n/a: route` gate whose
  route entry is now `run`, and any other whole-stage `n/a` (G2/G3, G4, G9) whose entry is `run`, unless
  it is a config `n/a` (`n/a: no <x> config`) — §sc-ship G12 and the G12 row of §ship-cycle — Gate criteria.
- **Design-only route.** When the criteria end in a design document rather than a PR — a data model for
  another team, a review of an existing design, an interface contract — the route may be
  `state.route.kind = "design-only"`, confirmed at G1 like any route: `sc-design` runs (architect + critic,
  or critic only on an existing design), the code stages are `skip: design-only route`, and `sc-ship`
  replaces the PR with a document sign-off. It is the one route where `sc-implement` and `sc-review` do not
  run — the critic, a separate agent run to zero objections, is the independent review — and it keeps every
  floor that does not need code (§`${CLAUDE_PLUGIN_ROOT}/docs/design-only-route.md`). Choosing it is never
  the agent's call alone: "it is design only" outside a confirmed route is the skip this rule exists to stop.
- **One stage's job → no cycle.** When the criteria reduce to a single stage's work ("just review this
  branch", "just critique the design", a parity audit), recommend that skill standalone — `sc-review`,
  `sc-design`, `sc-audit` — over a pipeline. If the user takes it, end the cycle `cancelled` with a log row
  naming the skill, then run the G13 subset that applies: archive the log
  (§`${CLAUDE_PLUGIN_ROOT}/docs/gate-log.md`); remove a worktree PREFLIGHT created, unlinking
  shared dep stores first (§sc-ship G13 step 1); delete the branch, from the base, only if PREFLIGHT created
  it (`state.branchCreated`) and it has no commits beyond the base; delete the state file. A standalone skill
  ignores a terminal state file; the §core outcomes ride with that skill.
- **No route** (a cycle started before 0.3.13): stages decide from the tier and their own `n/a` as before;
  the reconcile does not reconstruct one.
