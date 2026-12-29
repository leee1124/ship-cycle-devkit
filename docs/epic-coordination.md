# Epic coordination

Part of the `ship-cycle` skill, kept here so that the skill stays short. Read it when one goal runs as several PRs (`state.epic`), or a stage has stalled. A session that only coordinates uses `sc-coordinate`.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
For several independent goals, use §Work planning — several requests at once.

An epic runs a goal as serial cycles, one PR each; without `state.epic`, single-PR behaviour is unchanged.
In an epic, deliberately unfixed findings (G8 Low, QA, deferred design points) become carries with targets.
Carries never replace §core 5 issue filing for out-of-scope defects; those still get issues.
The coordinator only spawns orchestrators, relays owner questions and merges via the route's host adapter.
It does not carry cycle state in its own context.
**One live owner per cycle, checked before you call it running** (#161, #162): record `state.owner` and
`state.dispatches`, ask the host whether the agent is alive, and spawn no second orchestrator for an item. An
orchestrator that is itself a subagent runs its children in the foreground and returns only at a hand-back point.
Rules, hand-back format and answer receipts: `${CLAUDE_PLUGIN_ROOT}/docs/cycle-ownership.md`.
The next PR starts a fresh orchestrator from the epic file, archived gate log and `state.artifactDir`.
Do not resume the previous PR's orchestrator: it re-reads its whole context.
A forced mid-gate hand-back writes a `handoffs` entry with gate and stage in `notes`.
The fresh orchestrator resumes that cycle with normal resume reconcile; keep loop counts and caps.

Overlay `epic.stallMinutes` defaults to 60; copy it to the epic file's `stallMinutes` at G1.
Outside an epic use overlay `env.stallMinutes`, default 60.
Idle longer than `stallMinutes` by the gate log mtime → check the markers below; log age alone is not a stall.
Check agent completion notices, `implStatus`, worktree git state and PIDs; report findings to the user.
The watchdog never kills an agent or clears a gate by itself.
