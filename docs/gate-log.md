# Gate log — the append-only record beside the state file

Contents: Gate log · Format · Who appends · Lifetime, archive and git

## Gate log

The record of how a cycle got where it is, which survives the merge, is an **append-only gate log** in the host's state directory, beside the
state file: `<state dir>/<branch-slug>.log.md`, where the state dir is `.claude/ship-cycle/` on Claude Code
and `.codex/ship-cycle/` on Codex (§`${CLAUDE_PLUGIN_ROOT}/docs/runtime-adapters.md`; same slug, same
working directory, §state-file.md — The slug). The rest of this section writes the Claude path; read it as the host's.

**The state file stays authoritative.** The log is a history for humans, sc-ship's PR summary and
`/resume`'s explanation; no gate, loop count, reconcile row or stage choice is ever *decided* from it. When
the two disagree, the state file wins and the disagreement is reported — the log is not evidence for a
`pass` (§state-resume.md — Resume reconcile: inference only lowers).

## Format

PREFLIGHT's init creates the file with a header line naming the exact `branch` and `goal` and a table
header; every transition after that appends **one row**:

```markdown
<!-- ship-cycle gate log · branch: feat/rate-limit · goal: add rate limiting to login -->
| at (UTC) | stage | gate | result | evidence |
|---|---|---|---|---|
| 2026-11-04T09:02:11Z | sc-brainstorm | — | enter | PREFLIGHT: size M, nature backend, risk auth |
| 2026-11-04T09:20:40Z | sc-brainstorm | G1 | pass | acceptance criteria: <artifact dir>/criteria.md |
| 2026-11-04T09:20:41Z | sc-brainstorm | route | confirmed | stages.sc-design: skip |
| 2026-11-04T09:21:05Z | sc-design | G2/G3 | n/a: route — config bump, nothing to design | — |
| 2026-11-04T10:02:13Z | sc-implement | G6 | fail (loop 1/3) | 2 new failures: RateLimitTest#burst |
| 2026-11-04T10:40:56Z | sc-implement | G6 | pass | coverage 84.2% ≥ floor 78.1 · tree 4b1e… |
| 2026-11-04T11:15:00Z | parked | — | parked | waiting on product for the limits · resume sc-review |
| 2026-11-05T08:00:12Z | sc-review | G8 | cleared | reconcile: tree changed since G8 |
```

- **at** — UTC ISO-8601 with `Z`, second precision.
- **stage** — the stage recorded in state when the line is written (one of §state-file.md — Stage values).
- **gate** — the gate id as the gate table writes it (`G7b`, `G2/G3`), `—` for a stage change, or `route`
  for a route-plan change (written by sc-brainstorm at G1, and by whoever grows or re-confirms the route —
  the orchestrator, a stage's "Route first" check, sc-tdd finding a contract), or `cross-artifact` for a run
  of the cross-artifact check (result `clear`, `blocked` or `n/a: <reason>`), or `manual-gate` for a
  pre-merge manual-gate item's outcome (result `pending`, `passed`, `failed (loop n/3)` or `waived`;
  evidence: the item's `id`).
- **result** — exactly the value written to `gates` (`pass`, `fail`, `degrade`, `checklist`, `skip`,
  `n/a: <reason>` with the reason verbatim), plus `(loop n/3)` on a `fail`; for a stage change `enter`,
  `parked`, `resume` or the terminal value; for a `route` row `confirmed`, `grew` or `reconfirmed`
  (evidence: the `state.route` keys it changed, e.g. `stages.sc-design: run · loop cap G8`, or for a
  routing change the `models.<k>` / `effort.<k>` keys); `cleared` for
  a reconcile clear; `deferred: <part>` for each manual-gate deferral as it is recorded.
- **post-hoc G4** — work adopted into a cycle after code already existed (§sc-start — Entry triage, late
  entry) cannot show a Red that was never seen: the G4 row is `pass` with evidence
  `post-hoc: Red not observed before code · <tests or sha>`, and sc-ship's summary shows it as written.
- **red-skipped G4** (#157) — tests written first but the failing run not executed: the G4 row is `pass` with
  evidence `red-skipped: <reason>`; sc-ship's G11 claim map shows it automatically for the claims those tests
  cover, and the PR body carries the reason.
- **evidence** — a short pointer, never the evidence itself: a path, a test id, a tree id prefix, a job id,
  a CI link; `—` when there is none. A G2/G3 row written after a finished critic round names the round and
  its mode: `critic round <n> · delta|full|verify · <k> open` (§sc-design — Repeated critic rounds).

<!-- gate-log-cell-escaping -->
**Cell escaping — one rule, applied exactly once, by whoever writes a cell from raw text:** first each
newline (CR, LF or CRLF) → one space, then cut to **200 characters** (a cut cell ends with `…`), **then**
`|` → `\|`. Cutting before escaping means a cut never splits a `\|`. The log writer applies it when it
appends a row, so a log cell is already escaped: sc-ship's Gate summary **copies log cells as they are**
and escapes only the cells it sources from `gates` itself (`log≠state` and `(no log row)` rows) —
escaping a log cell again would turn `\|` into `\\|`. Free text (an n/a reason, a parked reason, an
evidence pointer) is the only thing that can break a row; an unescaped `|` shifts every later column and a
newline ends the row early. "Verbatim" for a reason carried into a cell (G12's n/a reasons included)
means verbatim up to the cap.
<!-- /gate-log-cell-escaping -->

**Route rows** (gate `route`) are not a gate: the Gate summary and the reconcile skip them, and sc-ship
renders the latest one as a line under the summary table. **Cross-artifact rows** (gate `cross-artifact`,
one per run of the check — `${CLAUDE_PLUGIN_ROOT}/docs/cross-artifact-check.md`) are not a gate either and
are skipped the same way; the gate they feed reads `state.crossArtifact`. **Manual-gate rows** (gate `manual-gate`) are not a gate
either and are skipped the same way; the Manual gate line reads `state.manualGate`, and a failed item's
gate `fail` and G12 `fail` get their own rows after it (§sc-ship).

**Sub-check rows.** sc-ship's release checklist (overlay `releaseChecklist`) appends one row per item
with `gate` = `G12` and evidence `releaseChecklist.<id>: exit 0 · tree <prefix>`. These are sub-check rows,
not the G12 value: the Gate summary and the reconcile take the latest G12 row whose evidence does not
start with `releaseChecklist.`. A failing item sets `gates.G12 = fail` first, then appends its row.

## Who appends

**Whoever writes a gate value or a stage change appends its line in the same step** — the stage skill
setting `gates.<G>`, PREFLIGHT entering the first stage, a stage handing over to the next, the loop-back
that records a `fail`, parking (§state-resume.md — Parking step 4), a resume (one `resume` line plus one `cleared` line per
gate the reconcile cleared), and a terminal `stage`. Write the state first, then the line: a crash between
the two leaves the log one row short, never ahead of the state. The one exception is G13 (§Lifetime).

**Do both with one call (#196)**: `node "${CLAUDE_PLUGIN_ROOT}/scripts/cycle-state.cjs" gate --state <state file> --gate G6
--result pass --tree <tree id> --evidence "<pointer>"`. It also has `clear`, `stage`, `route` and `check`; it counts the
loop of a `fail`, escapes the cells and refuses a bad value without writing anything. The script's header lists the
options. `fail` counts a loop on G1–G9 and is bare on G10–G13; `--loop keep` writes the stored count again (a manual-gate
item at the cap). By hand as above: parking, `manual-gate`, `cross-artifact`, `deferred:` and checklist rows, and
everything when there is no `node`. If `CLAUDE_PLUGIN_ROOT` is unset in your shell, write the plugin's path out.

**Never rewrite, reorder or delete a past line** — a cleared gate is a new `cleared` row, a retry is a new
row, a corrected mistake is a new row that says so.

A cycle started before 0.3.7 has no log. Do not reconstruct one from the state; create the file at the next
transition with a first row `| <at> | <stage> | — | resume | log started mid-cycle (pre-0.3.7 state) |`.

## Lifetime, archive and git

The log sits in the state dir, which is gitignored run-state like the state file — never commit it (the PR
body's Gate summary is the committed, reviewable record). It is outside the tree identity for the same
reason the state file is (§state-file.md — Tree identity), so appending never invalidates a gate.

**Archiving** — the one procedure, used at G13 and at init:

1. Target dir: the **main checkout's** `<state dir>/archive/` — the main checkout is the first entry of
   `git worktree list`, because a cycle's worktree is removed with its live log inside it. Create it with
   `mkdir -p`.
2. Name: `<branch-slug>-<YYYY-MM-DD>.log.md`, the date in **UTC**. If that name exists, add `-2`, `-3`, … —
   an archive is never overwritten. The existence check and the move are not atomic; two archivers racing
   for one name is accepted, because only one cycle owns a slug at a time (§state-file.md — Collision guard).
3. **Move** the live log there (do not copy and leave it).

**At G13** sc-ship archives the log **before** it removes the worktree. G13's own outcome is then written
**only** to the archived copy — the final row goes to the archive *instead of* to the state file, because
the state file is deleted in the same step and nothing would read it.

**At init**, when PREFLIGHT replaces a state file — a fresh cycle on a branch whose previous file is
terminal, or a parked one the user chose to replace (§state-resume.md — Resume and selection) — it archives any existing live
log for that slug first, then creates the new one. A new goal never appends to the previous goal's log;
the `goal` in the header is what tells the two apart in the archive.

The kit **never prunes** `archive/`; it lives until the user deletes it. The freeze scan and `/status`'s
cycle list read `*.json` only, so neither a live log nor an archive is ever mistaken for a cycle.
