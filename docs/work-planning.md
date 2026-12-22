# Work planning

Part of the `ship-cycle` skill, kept here so that the skill stays short. Read it when more than one cycle item is handed over, or a new one arrives while planned groups still run.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
After Entry triage, before PREFLIGHT, plan only over items triaged as cycles. Plan when
more than one cycle item is handed over, or a new cycle item arrives while planned groups are still running.
Group by shared rule area or files, shared verification setup (suites, QA screens or device pass), size
and risk. A high-risk item gets its own PR/review; split mixed-risk groups.

- **One cycle / one PR:** same area or verification setup, each item small, similar risk.
- **One orchestrator, serial PRs:** related items that must merge separately (different risk or reviewers).
  The one orchestrator pays the handoff/rule reads once and reuses any shared dependency cache the overlay supports;
  each PR still runs its own PREFLIGHT and its own G13 cleanup;
  worktree use follows PREFLIGHT's isolation rules.
- **Separate, in parallel:** only when independent in files and rules AND parallelism buys wall-clock:
  critical paths are not all serialized on the same heavy lock or device. Design-only / read-only work
  is the usual good parallel candidate (§`${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md`).

Show one line per group before spawning or any PREFLIGHT; the user's override wins:
`plan: <group> = <items> → <one PR|serial PRs|parallel> — <reason>`
This is judgment with a stated reason, not a numeric cap: no maximum group size or cycle count.
A group without a reason is not a plan. Each cycle still gets its own route plan at G1.

A serial-PR group is not an epic unless the items share one goal and the user explicitly confirms an epic plan
per §Epic coordination. Planning writes no epic file and no state file; each cycle's state is unchanged.

**Re-plan when a new cycle item arrives while planned groups are still running:**
plan it against those groups and show a new plan line; never spawn by default. Join a group with the same area that has not reached PREFLIGHT or is still open,
queue behind it, or start separately with a reason. Joining a cycle already past G1 needs that cycle's G1 re-plan
for the scope change; otherwise the item waits for the next PR.
