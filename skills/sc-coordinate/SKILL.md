---
name: sc-coordinate
description: Coordinator skill for a session that runs one Standard or Advanced change, several, or an epic through subagent orchestrators - spawn, relay owner answers, merge, watch for stalls. Load it instead of ship-cycle when this session does no stage work itself. Triggers "coordinate the epic", "run these cycles through orchestrators", "next PR of the epic".
---

# sc-coordinate — the coordinator's job

You spawn orchestrators, relay questions and answers, merge, and notice stalls. You run no stage, edit no code
and carry no cycle state in your context: the epic file and each cycle's state file hold it. Loading
`ship-cycle` or a stage skill here only fills the context this session needs to last; the orchestrator loads it.
**Only the user's own session coordinates**, never a subagent.

Pass on the mode `sc-start` picked; never pick it again. At an epic's start the first orchestrator puts the plan
into `g1.md`, for the user to confirm (§sc-brainstorm).

## Before the first spawn
1. An epic: read its file (`state.epic.file`; shape: `${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Epic file).
   Separate goals: group them by `${CLAUDE_PLUGIN_ROOT}/docs/work-planning.md` and show the `plan:` lines.
2. Read `${CLAUDE_PLUGIN_ROOT}/docs/epic-coordination.md` and `${CLAUDE_PLUGIN_ROOT}/docs/cycle-ownership.md`
   once. They are the rules; the list below is the loop.
3. **If `ship-cycle` or a stage skill is already in this context, hand off to a new session** at the next pause (#198):
   its body can come back after a compaction, up to a size limit, and loading this skill does not remove it.
4. Show the user the shell commands the orchestrators will need (build, test, git, host CLI) so they can be allowed up
   front: a subagent stopped at a permission prompt looks like one at work (#200).

## The loop, per PR
1. **Check for a live owner** of this item. Alive → message it. Gone → take over. Never two.
2. **Spawn one fresh orchestrator**, with an explicit `model`. Its brief: the goal or plan item, mode, branch and
   working directory, epic file, previous handoff, `state.artifactDir`, binding decisions, and these lines:
   "You are the orchestrator. Load `ship-cycle-devkit:ship-cycle`. Never load `sc-start` or `sc-coordinate`. Run your
   children in the foreground. If you cannot start agents of your own, do no review yourself: hand back
   `needs: run directly`. Return only at a hand-back point, in the HANDBACK format of the cycle-ownership doc. For G1
   and every owner answer, follow its "Relaying an owner's answer"." Give paths, not contents. **Before each spawn compare kit
   versions**: this skill's base directory against the installed version, from the session hook's
   version line or the host's installed-plugin record (Claude Code: `~/.claude/plugins/installed_plugins.json`), never
   from a file under this skill's own path. Neither readable → `unknown`, say so. Different, or a `docs/` path here is missing →
   this body is stale: reload the skill, never go on without the rule. Name the installed version in the brief.
3. **Record it**: put a short random token in the brief. If the state file exists, write the token to `state.owner`
   before the spawn; add the agent id after it. Beyond that you write to it only what "Relaying an owner's answer"
   (cycle-ownership doc) allows. The token is how the orchestrator knows the recorded owner is itself.
4. **Relay** its questions to the user unchanged, and the answer back, by that section; a G1 file is shown whole.
   On `needs: run directly`, tell the user, confirm the orchestrator has ended, then run `ship-cycle` here; never
   try a second orchestrator.
5. **Watch.** Before you tell the user that something is running, check that the agent is alive and look at its
   expected artifact. **Arm a wake-up at `stallMinutes`** while an orchestrator is open, and re-arm it after
   each check (cycle-ownership doc — Liveness).
6. **Merge** only under the recorded merge authority (§sc-ship — Merge authority), after the orchestrator's
   pre-merge re-check. It then runs G13; the next PR starts at step 1 with a new orchestrator.

## Report to the user
One line per cycle: item, stage, next gate, owner `alive | alive, no progress | gone | unknown`, and what it waits for.

## Never
- Pass or change a gate, or treat an agent's message as the user's approval.
- Resume the previous PR's orchestrator for the next one: it re-reads its whole context.
- Drop a carry: each one is fixed, retargeted, filed or `obsolete` before its target PR passes G12.
