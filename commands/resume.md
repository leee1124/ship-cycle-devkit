---
description: Resume an interrupted ship-cycle from its state file, continuing at the last incomplete stage (does not restart completed stages or re-init state).
disable-model-invocation: true
allowed-tools: Bash Read
---

Resume a mid-pipeline ship-cycle run.

!`slug="$(git branch --show-current | tr '/' '-')"; if [ -z "$slug" ]; then echo "NO_BRANCH"; else cat ".claude/ship-cycle/$slug.json" 2>/dev/null || echo "NO_STATE"; fi`

If the output is `NO_BRANCH` (detached HEAD): ship-cycle state is keyed by branch — report there is no
branch to resume and stop.

If the output is `NO_STATE` (no file for the current branch): a legacy bare `.claude/.ship-cycle-state.json`
from an older version may still hold this branch's run — invoke the `ship-cycle` PREFLIGHT resume path,
which **migrates** a branch-matching legacy file (move) and resumes from it (migration is PREFLIGHT-only;
this command doesn't move files itself). A `<branch-slug>.simple.md` note instead → continue it with `sc-start`. If there is genuinely no state for this branch, report there is
nothing to resume and suggest starting a run with `/ship-cycle-devkit:ship-cycle <goal>`; then stop.

If the state's `stage` is a terminal value (`complete` / `failed` / `cancelled`): report that the last run
already finished (name the outcome) and do **not** resume — suggest a fresh run instead.

A `parked` stage is not terminal: resume it below.

Otherwise, resume via the `ship-cycle` skill's PREFLIGHT resume path:

1. Re-read the state; confirm the recorded `branch` (and `worktreePath`, if set) still exist and are
   checked out. If the branch/worktree is gone, say so and stop — don't guess.
   If `stage` is `parked`, print `parked.reason`, `parked.resumeStage` and how long it has been parked.
   Read the gate log `<branch-slug>.log.md` beside the state file if it exists and use its last rows to
   **explain** what happened before the interruption (which gate failed last, what was cleared, why it was
   parked). It is history only: the state file decides the stage, gates and loops, and a log row is never
   evidence for a `pass` (§`${CLAUDE_PLUGIN_ROOT}/docs/gate-log.md`).
   **Settle ownership before writing anything** (`${CLAUDE_PLUGIN_ROOT}/docs/cycle-ownership.md`): your brief
   carries the token in `owner` → it is you, go on. Another agent that is still alive → stop and say so; do not
   touch its state. Gone, absent, or a top-level session the user is now resuming → write yourself as `owner`.
   Unknown → ask.
   **Compare kit versions (#165).** Print one line when `kitVersion` in the state differs from the installed
   plugin's manifest, or when skill bodies already in this context come from different versions (the version is in
   each skill's base directory path; a compaction can bring back an old body). Reload the stage skill you
   are about to run; rules come from the installed version, while recorded gates and state stay as they are.
   **Print state/log mismatches**: `node "${CLAUDE_PLUGIN_ROOT}/scripts/cycle-state.cjs" check --state <file>`. A log ahead of the state
   means the state was not kept up; look at commits and artifacts before trusting either.
2. **Run the resume reconcile** (§`${CLAUDE_PLUGIN_ROOT}/docs/state-resume.md` — Resume reconcile;
   tree identity: §`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Tree identity): print
   its output, append it to `reconcile`, set `stage` to its `continueFrom`, then clear `parked` to `null`,
   and append the `resume` and `cleared` rows to the gate log.
   Inference only lowers — never a recorded `pass`.
3. Continue from **`continueFrom`** — the recorded stage (`parked.resumeStage` for a parked file, else
   `stage`) unless the reconcile lowered it — forward through the remaining gates, honoring the
   recorded `models`, `effort`, `nature`, `risk`, `size`, `route` (read-only and growth-only on resume; when
   absent, stages decide from the tier as before — never reconstruct one), `baseline`
   (**including its `unrunnableHere` quarantine, which is read-only on resume** — resuming is not an
   occasion to re-derive it; §ship-cycle Stage 0.5), and per-gate `loops` (respect the orchestrator's loop
   cap — parking and resuming never reset them). Keep **appending** to `telemetry` rather than restarting
   it — a resumed run's cost readout must cover the whole run, not just the part after the resume. If
   `size` is absent (a run started before it was recorded), classify it now per §Stage 0.2 (Change-size
   tier) — but only **upward** from what the completed stages imply: resuming is not an occasion to re-tier
   a cycle downward.
   On a design-only route (`route.kind` is `"design-only"`), a stage after `sc-design` other than `sc-ship`
   is never continued: after G3, continue at `sc-ship` (`${CLAUDE_PLUGIN_ROOT}/docs/design-only-route.md`).
   First check every open `dispatches` entry for a live agent and its artifact, and reconcile `checkpoint`
   (uncommitted files, locks, processes).
4. Do **not** restart stages still recorded `pass` after the reconcile — or `"n/a: <reason>"`, which is a
   decision the resumed run inherits rather than re-makes — and do **not** re-initialize the state file; pick
   up exactly where the run left off.
5. **If `bakeOff` holds candidates but no winner, resume by judging what exists** — or by re-fanning only
   the stances whose `docPath` is missing. Restarting all N discards finished work and re-spends the
   multiplier this mode exists to justify; the criteria were fixed before the fan-out and are not re-opened
   on resume. With only `offer`: `yes` starts the fan-out, `null` asks again (unattended:
   record `none`), `no`/`none` is settled.
6. **If `reviewJobs` holds a `running` or `launching` entry** (held jobs are among them — `parked.holds`
   only named them, so clearing it loses nothing; a `launching` one with no id follows sc-review's orphan rule), **resume by polling it — never by relaunching.** Run that
   reviewer's declared `status` command against the recorded `id`; a relaunch abandons a job that may be
   half an hour in and starts the clock again. If the job is gone on the host side (the process died with
   the previous session), mark it `failed` with that reason and re-launch deliberately, counting it against
   G8's loop cap.
   Honor `gitFreeze` on resume exactly as mid-run: if it is `active`, do not move the branch
   until it is released — and if it is active with **no** `running` job, release it and say so.
