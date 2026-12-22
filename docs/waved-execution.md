# Waved execution of a large single-stack change

Part of the `sc-implement` skill, kept here so that the skill stays short. Read it when one change touches many files of the same stack.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
When one change touches **many files of the same stack** (a design-system reskin, a codemod/rename across
a layer), worktree-per-stack doesn't apply — the collision risk is *within* the stack. Wave it:
- **Wave 0 (serial foundation)**: the shared single-file bottlenecks everything else imports — tokens/
  theme, shared wrappers, motion/util infra, **pre-registered i18n keys**. One agent; must land before any
  parallel wave.
- **Waves 1..N (parallel)**: partition the remaining files into **exclusive ownership sets (zero overlap)**
  — one agent per set, so N run concurrently without touching the same file. Barrier between waves; verify
  (typecheck/build) at each barrier.
- **Atomic contract-change rule**: the owner that changes a shared symbol's signature/type also updates
  that symbol's **call sites in the same wave** — otherwise the barrier's global typecheck goes red between
  waves. Pre-plan which call-site files each signature change reaches.
- **Shrink the blast radius — contract changes in a serial micro-wave.** With dozens of call sites the risk
  isn't the leaf reskins, it's the few edits that touch shared contracts. Land **signature/type changes and
  their call-site updates as their own serial step, verified once**, *before* the parallel leaf waves start
  — then a parallel agent literally can't red the types. (The atomic rule, pushed one step further.)
- **"Verify in the loop" has a precondition.** Forcing each parallel agent to run `tsc`/build inside its own
  loop is only safe when agents are **worktree-isolated** — in a *shared* working tree a whole-project
  typecheck sees every agent's half-finished edits and flags errors in files the agent doesn't own (false
  alarms; agents may "fix" each other). So either isolate (`isolation: worktree`, costly at high fan-out)
  and self-verify, or keep a shared tree with a **single barrier typecheck** and, on failure, **bisect —
  map each error to its owning file → re-dispatch only that owner**, rather than stalling the whole wave.
- **Wave check at each barrier (Tier L).** Once a barrier's build/typecheck is green and a later wave
  remains, one cheap read-only reviewer reads that wave's diff — a cold pass, then spec alignment — before
  the next wave starts; the same holds at a multi-stack contract-first barrier. It is advisory: only a
  verified design-level finding stops the waves (routed as the `BLOCKED` (design defect) row), and its
  unresolved items reach G8. Record every green barrier in `state.waveBarriers`, checked or not; unless
  `state.route.waveCheck` skips it, append to `state.waveReviews`; what it cannot verify from the diff goes
  to `state.unverifiable` (`source: "wave:<N>"`) for sc-review to disposition. Rule:
  `${CLAUDE_PLUGIN_ROOT}/docs/wave-check.md`.
- **Resource-aware concurrency**: the full suite, builds and emulators agents launch are the heavy part
  (separate agent processes cost memory too). Run them under overlay `env.heavyLock` per
  `${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md`; with no `heavyLock` on a small host, run heavy-launching agents
  sequentially.
