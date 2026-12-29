# Cycle state — resume, parking and reconcile

The state file's shape is in `${CLAUDE_PLUGIN_ROOT}/docs/state-file.md`, the gate log in
`${CLAUDE_PLUGIN_ROOT}/docs/gate-log.md`.

## Resume and selection

Read `.claude/ship-cycle/<current-branch-slug>.json`:

- a mid-pipeline `stage` → resume that cycle (reconcile first, §Resume reconcile);
- `parked` → **ask "resume or replace?"** — PREFLIGHT with a new goal never resumes it silently and never
  overwrites it silently, because the file is the only record of where the cycle paused. `/resume` is the
  explicit "resume";
- `complete` / `failed` / `cancelled` / absent → a fresh cycle for this branch (init a new file).

## Parking

Park from **any** non-terminal stage, on the user's
request:

1. **Stop in-process work.** Let stage subagents finish or stop them; they die with the session anyway, and
   a stopped one's output is not a result (§Resume reconcile).
2. **Settle review jobs.** Poll each `running` or `launching` `reviewJobs` entry once (a `launching` one with
   no id is resolved as sc-review's orphan rule says). A **live-tree** job (`snapshot: false`) holds the
   freeze for as long as it runs, and a parked branch may sit for days — so **refuse to park** while one is
   active: supersede or cancel it, or re-launch it on a snapshot and release the freeze, first. A
   snapshot-mode job reads a copy, not the branch, so it may stay running and be held.
3. **Record what is still live.** Name every still-`running`/`launching` job in `parked.holds.reviewJobs`,
   and set `holds.gitFreeze: true` if the freeze is still `active` (it can only be a snapshot-mode freeze
   mid-capture; a stale one is released here). A cycle must not park with a live job or an active freeze
   that `holds` does not name — an unrecorded hold is invisible to every other cycle's freeze scan.
4. Write `parked = { reason, resumeStage: <the stage being left>, at, holds }`, then `stage = "parked"`,
   and append a `parked` line to the gate log (§gate-log.md).

A held freeze stays binding while parked, for this cycle and for every other cycle's freeze scan — with one
release valve, because nobody may be around to release it: **another cycle may release a parked cycle's
freeze** once every held job is terminal or older than overlay `maxWaitMinutes`. It sets `releasedAt` and
`releasedBy: <its own branch>` in the parked file and touches nothing else there. Re-read that file
immediately before writing, and abort if its `stage` or `gitFreeze` changed since the check — the owner may
have resumed, and a release racing a resume frees a branch its owner is about to freeze again.

Parking is not a gate outcome: it records nothing in `gates`, and it **does not reset `loops`** — a pause is
not a fresh attempt, so the cap survives it.

## Resume reconcile

When a session ends, in-process subagents die and the state file outlives them, so the file can claim more
or less than the worktree shows. `/resume` and PREFLIGHT's resume path run this before continuing.

The **recorded stage** is `parked.resumeStage` when `stage` is `parked`, else `stage`. The reconcile
compares worktree evidence with it and with `gates`:

| evidence | mismatch it reports | effect |
|---|---|---|
| a tree-dependent gate (G5–G9) with any value — `pass`, `degrade`, `checklist`, `fail`, or a diff-dependent `n/a` such as `n/a: Tier S — <reason>` — whose `gateTrees[G]` is missing, or differs from the current tree identity outside the docs globs (§state-file.md — Tree identity). Only a config-based `n/a` (e.g. `n/a: no releaseSmoke config`) and, with `route.kind = "design-only"`, `n/a: route — design-only route` are exempt | the gate judged a different tree | clear the gate (clearing G9 also clears every `releaseSmoke` entry, `"n/a"` included — applicability depends on the diff); continue at its owner |
| populated `state.artifactDir` whose directory is missing on disk | missing artifacts | report and clear every gate whose evidence lives there regardless of recorded value (`pass`, `degrade`, `checklist`, `n/a` with evidence); clearing wins |
| absent `state.artifactDir` (before 0.3.38) | unknown artifact directory | record the directory stages actually used if found; else report |
| `state.epic.file` missing on disk | missing epic file | report and park; never recreate silently |
| stale `offEqualsBase[<flag>].tree` vs `gateTrees.G9` | stale OFF evidence | clear it and G9; never reuse |
| `owner` naming another agent, or a `dispatches` entry with `endedAt` null | who is alive (§cycle-ownership.md — Liveness); settled before this reconcile writes anything | the token in your brief → it is you; owner alive → stop, one owner per cycle; gone → take over and close the entry; unknown → ask |
| a non-null `checkpoint` | work cut off inside a stage | compare its files, locks and pids with the machine (§cycle-ownership.md — Checkpoint); never clears or passes a gate by itself |
| `pendingDecisions` on resume | owner answers pending or recorded | keep every entry as is |
| uncommitted or untracked files (`git status --porcelain`) | changes while the recorded stage is before `sc-tdd` | report only — tree-dependent gates are judged by the row above |
| commits since the base (`git log <base>..HEAD`) | code committed while the recorded stage is before `sc-tdd` (not on a design-only route, whose commits are design docs); a G4/G5 `pass` with no change at all | report; clear a pass that lost its evidence |
| test files in the diff vs the base | **tests exist but G4 not recorded** | continue at `sc-tdd`, which confirms Red (against the base if code is already there) before recording G4 |
| a recorded `pass` whose other evidence is gone — a missing artifact path, coverage report or test file, or a verified required source whose transcript path no longer exists | the gate and what vanished | clear the gate; reset that required source to `pending`; continue at its owner |
| a `qaEnv` with `restored` absent or not `true` | environment restore pending or mismatched | report and run restore with read-back before continuing; never clears a gate by itself |
| a `manualGate` entry `passed` or `waived` whose `tree` differs from the current tree in a file under its `covers` (all files when absent) | an outcome on a tree that has since changed | set it back to `pending` and write a `manual-gate` row; never clear the entry |
| a G5/G6 `pass` or `checklist` with a `testReports[G]` nature entry that is not `pass`, `n/a: <reason>` or (`checklist` only) `deferred: …`, a nature in `state.nature` with no entry, a `treeAfter` that differs from `gateTrees[G]`, a `"deferred: …"` string that does not name every suite of the nature or names one not in `baseline.unrunnableHere`, a `pass` with a `"deferred: …"` string entry or a non-empty `deferred` id list, or a `checklist` with neither (except a G6 whose `coverage` entry is `undetermined (ci-deferred)`) — while `testReports` exists; or with no `testReports` key at all | a pass on a stale, raced or missing test report; no key at all (a cycle started before 0.3.32 has none) | clear the gate and continue at `sc-implement`; only a wholly absent `testReports` key is report only |
| a gate recorded `pass` for a stage **after** the recorded stage (G8 `pass` while it reads `sc-tdd`) | a pass the pipeline could not have produced yet | clear the gate |
| subagents running when the session died — the recorded stage, `bakeOff` candidates without a `docPath`, `reviewJobs` still `running`/`launching`, a wave check whose barrier qualifies — `route.waveCheck` is `"run"`, a later wave exists, the `waveBarriers` entry is `tier` `L` and not superseded, and no `waveReviews` entry has that barrier's `tree` | their output is lost: partial files are evidence to inspect, not results | their stage is not done; a review job is polled, never relaunched (`/resume` step 6); a wave check is rerun — cheap and idempotent |

**Inference only ever lowers.** The reconcile may move the stage earlier and clear a `pass` (to `—`); it
never turns a `route` entry from `run` to `skip` (a missing `route` stays missing, §state-file.md — Shape); it
never records a `pass` and never continues later than the recorded stage, however finished the worktree
looks — a gate passes only when its stage produces the evidence. Continue from the earliest stage any row
points at.

**Debug entries survive the reconcile.** `debug` is never cleared or trimmed by a resume, whatever it
clears: the rejected entries survive a restart, so no disproved cause is retried by the next session or
agent. Entries are written from a finished report only, so none is ever
pending; a round that died without reporting left no entry, and its hypothesis is simply untested.

**Rulings survive the reconcile.** `rulings` is never cleared or trimmed by a resume, like `debug`:
entries remain audit history; reuse requires the tree and criteria snapshot checks in §state-file.md — Shape.

**A clear does not count against `loops`.** The cap also counts each decision-delta reopen round. A clear
means the evidence for a past attempt is gone, not that the work failed.

Output, printed and appended to `reconcile`: `recordedStage`, `continueFrom`, each mismatch with its
evidence (path, sha, missing file), and the gates it `cleared` — or `no mismatches`. The gate log gets one
`cleared` line per cleared gate and one `resume` line (§gate-log.md).

Clearing G9 also clears `state.offEqualsBase`, for every result, including `fail` and `degrade`.
