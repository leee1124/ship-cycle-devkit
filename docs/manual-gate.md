# Outcomes of a pre-merge manual-gate item

Part of the `sc-ship` skill, kept here so that the skill stays short. Read it when anything is on the pre-merge manual gate.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
- **A pre-merge manual-gate item has an outcome, and a failed one loops back.** A check deferred past G12
  is still a gate: one that fails after the PR opened has otherwise no loop count, no cap and no route, and
  its fix rounds run outside the cycle. Each item above is one `state.manualGate[]` entry:
  - **Fields.** `from` (the gate that deferred it); `kind` — `check`, or `notice` only for a diff edit to
    `releaseChecklist` or a new checklist item not yet enforced (a closed list), which has no outcome and
    never blocks; `closableBy`, derived from the origin, never chosen — `reviewer` for a `manual: true`
    releaseChecklist item, `ci` for an unrunnable-here suite, a `deferred`
    test-report nature or id list or `ci-deferred` coverage (the CI job link),
    `agent` only for a G7b boot checklist item an agent can now run here,
    or unconditionally for a sibling-guard origin (§ship-cycle Stage 0.9), and `owner` for every other
    origin; `covers`, derived the same way G11's staleness diff is (the item's nature's `match` ∪ its
    declared `design.*` paths ∪ `visualCheck.sharedPaths`), or absent, meaning every file.
  - **Outcomes.** `pending` when the PR opens, then `passed`, `failed` or `waived`. A `passed` recorded by
    someone `closableBy` does not name is invalid. An owner's or reviewer's outcome is the user's own words
    from a user turn (§sc-retro — User turns), never an agent's relay of them; an agent's or CI run records
    the command, its own exit code and the capture or job link. `waived` needs the user's own words naming
    the item's `id`. A go to merge is never an outcome.
    Sibling-guard origins derive `closableBy: "agent"` unconditionally; enumeration is required for `passed`.
    A sibling guard item is `passed` only by a later `siblingGuards` entry
    with check-level `outcome: "checked"` on the current `baseSha` and no unresolved overlap.
    The agent records that entry (`at`, `baseSha`) as evidence with the command, exit code and capture;
    write the usual `manual-gate` gate-log row. If the host can never enumerate, the user may waive
    the item in their own words naming its `id`, under the same waive rule.
  - **On every outcome**, write a `manual-gate` gate-log row and, in the same step, patch the PR body's
    **Manual gate line** (under the Gate summary: `manual gate: <k> passed · <k> failed → loop <n>/3 ·
    <k> pending · <k> waived · <k> notice`, each item with its `closableBy`) and Gate summary, so a PR body written before a failure cannot still read
    clean.
  - **Stale.** A `passed` holds only for the tree it ran on (`tree`). At the pre-merge re-check and in the
    resume reconcile, a `passed` whose `tree` differs from the current tree in any file under its `covers`
    (`git diff --name-only <tree> <current tree>`) goes back to `pending`, with a row. A `waived` is
    treated the same way. A base merge at G12 counts the same way.
  - **The merge waits until every item is `passed` or `waived` on the current tree** (§Merge authority).
    The user may still merge in the host (under any `vcs.mergeAuthority`); if the host shows a merge with
    items not `passed` or `waived`, G13 records them, prints them loudly and lists them in the cost readout.
  - **A failed item re-enters the cycle as a failure of the gate in its `from`** — G9 for a sc-qa or G11
    item, or when `from` is unknown — never a fresh count on another gate: a late external-review item
    counts in `loops.G8`. One report of failures is one fix round: add one to that gate's `loops` once, and
    every failed item in the report records the same `loop` (shown `failed → loop <n>/3`). **When one report
    fails items with different `from`s** (one red CI job failing a G5 deferred item and a G6 ci-deferred
    coverage item), the earliest of those gates is "that gate" for the count, the rows, the route and every
    failed item's `loop`, and no other gate gets a fail row; but if any of those `from` gates' `loops` is
    already 3, stop, park and ask the user as below, writing the `fail (loop 3/3)` row for the gate that is
    at 3. A G12-`from` item in such a report follows the same rule (`loops.G12` unchanged). If that gate's
    `loops` is already 3, do not add one: stop, park and ask the user (the one cap rule, §ship-cycle — Loop
    cap), writing the `manual-gate` row, the gate's `fail (loop 3/3)` row and the `parked` row. Otherwise
    write the `manual-gate` row, then the gate's `fail (loop n/3)` row, then `G12 | fail` (a bare
    `gates.G12 = "fail"`; `loops.G12` does not change). For an item whose `from` is G12 itself (a
    releaseChecklist item), there is one G12 row, `fail (loop n/3)`, and `loops.G12` takes the one. Route by that gate's "On failure" column — the
    red-gate protocol for G5–G7b and G9 (§`${CLAUDE_PLUGIN_ROOT}/docs/red-gate.md`), and a releaseChecklist
    item is fixed or removed by the overlay's owner as that rule says. A fix that adds structure goes to
    sc-design first (§`${CLAUDE_PLUGIN_ROOT}/docs/red-gate.md` — A fix that adds structure goes to sc-design
    first).
  - **Re-entry.** The fix is a code change, so on entry set G5–G11 to `—` (one `cleared` row per gate,
    evidence `manual-gate <id> failed`), and G5 through G11 run again on its new tree, whichever gate the
    item came from. A resolution that changes no file under the tree identity (a releaseChecklist item
    the overlay's owner removes, a base-commit failure filed and waived) skips the re-entry: only the
    item's outcome changes; its review is sc-review's delta re-review, which counts
    against G8's cap, so a G8 already at 3/3 parks here. Back at G12, the failed item is always re-run, and every
    `passed` item goes through the stale rule above.
  - `state.manualGate` is authoritative for outcomes after G12; `visualCheck` keeps its G11 value. A cycle
    started before 0.3.33 builds `manualGate` at G12 from the list above.
