# Cycle ownership — who is running this, and is it still alive

A state file says what a cycle last recorded, not that anyone is working on it. After a host or session
restart the agents are gone while the file still reads as in progress (#161), and an orchestrator that ends
its turn with children still running leaves a stage half done with nobody on it (#162). These rules apply to
every cycle, and matter most when an orchestrator is itself a subagent (§ship-cycle — Epic coordination).

Contents: Record the owner and every dispatch · Liveness — before you say "in progress" · Checkpoint inside a stage ·
An orchestrator that is itself a subagent · Relaying an owner's answer

## Record the owner and every dispatch

- **`state.owner`** — written when an orchestrator starts or takes over the cycle, before its first stage:
  `token`, the agent id the host gives (`null` for the top-level session), the session id when the host exposes
  it, and `startedAt`. PREFLIGHT writes it in every cycle, single-PR ones included.
- **The token says "this is me".** Whoever spawns an orchestrator makes a short random token, puts it in the brief
  and writes it to `owner` with the agent id from the spawn result (a name may stop resolving after a restart, an
  id does not). An orchestrator whose brief carries the recorded token is the owner, even when it cannot see its
  own agent id or query the host. On a takeover the spawner writes the new token with `agentId: "unknown"` **before**
  the spawn, and afterwards re-reads the file and changes only `owner.agentId`. If the state file does not exist yet, the orchestrator writes `owner` itself with that token
  and `agentId: "unknown"`, and the spawner fills in the id. It never writes `null` for an id it does not know.
- **`state.dispatches[]`** — one entry per stage agent, written right after the spawn: `agentId`, `stage`,
  `expects` (the artifact path the brief told it to write), `dispatchedAt`; `endedAt` when its result is read.
- **One owner per cycle.** Before spawning an orchestrator for a branch or an epic item, check for a live
  owner (below). Alive → message it, never spawn a second. Dead → take over: write the new `state.owner` first,
  then run the resume reconcile. Unknown → ask the user; two owners on one tree overwrite each other's work. When
  the recorded owner is a top-level session (`agentId: null`), the user running `/resume` here is that answer.

## Liveness — before you say "in progress"

Before telling the user that work is running, before waiting on it, and at session start for each non-terminal
cycle you coordinate, check each open dispatch and the owner:

1. **Is the agent alive?** Ask the host: its agent or task list, by the recorded id.
2. **Does the expected artifact exist**, newer than `dispatchedAt`?

| agent | artifact | say and do |
|---|---|---|
| alive | written since the last check, or idle under `stallMinutes` | running |
| alive | nothing new for `stallMinutes` | "alive, no progress": look at its last output; a permission prompt waiting for the user is a common cause |
| gone | present | finished or cut off: read it as evidence, not as a result (§state-resume.md — Resume reconcile) |
| gone | absent | **not running**: tell the user now, then re-dispatch or resume |
| the host cannot tell | either | "unknown, last recorded <time>" — never "running" |

A recent gate-log row or file time is not proof of life: it shows when something was last written. An old one is not
proof of a stall either: weigh agent state, artifact time and `checkpoint.at` together before you report one (#200).

**Something has to wake the watcher (#200).** With no message arriving, a coordinator gets no turn in which to look.
While an orchestrator or a dispatch is open, arm the host's scheduled wake-up or monitor at `stallMinutes`, re-arm it
after each check, and cancel it when none is open.
No such tool → tell the user once that a stall is noticed only at the next turn.
Nothing here kills an agent.

## Checkpoint inside a stage

Long stages die in the middle. At each sub-task boundary, and before any long wait, the agent doing the work
rewrites **`state.checkpoint`** (one object, not a history): `at`, `stage`, `task` (the current sub-task and
what is left), `uncommitted` (paths it changed), `locks` (lock files it holds) and `pids` (`pid`, `startedAt`
and `cwd` of processes it started). A subagent without write access to state returns the same fields to its
orchestrator. The stage's gate clears it to `null`.

On resume, reconcile it before continuing: compare `uncommitted` with `git status`, and treat edits nobody
listed as unreviewed input, never as finished work. Release a lock only when it is listed here and its holder
is gone. Stop a process only when the pid still matches its recorded `startedAt` and `cwd`; report any other.

## An orchestrator that is itself a subagent

Its turn ending hands control back to the coordinator, whatever its own children are doing.

- **Run children in the foreground.** Several foreground calls in one message still run in parallel. Do not
  start a background child and end the turn to wait for it.
- **Return only at a hand-back point:** the cycle finished, failed or parked; an owner question that blocks all
  remaining work; or a wait the host forces on you. "Waiting for my reviewers" is not one.
- An external review that must run in the background (§sc-review) is polled inside the turn, up to its
  `maxWaitMinutes`, while other work goes on.

**The hand-back**, when one is needed, is at most ten lines:

```
HANDBACK · <branch> · <finished | question | forced>
stage: <stage> · next gate: <G> · loops: <gate>=<n>/3
state: <state file path> · artifacts: <artifactDir>
open dispatches: <agentId stage expects> | none
needs: <the one question or the file holding them all, or the one next action>
```

Write it to `<artifactDir>/handback-<n>.md` first (`<n>`: highest there plus one); the returned text is a copy. A host may accept one report per
spawn (#199): after a resume, when the second is refused, send the text through the host's messaging instead.
**A completion notice without a hand-back means "paused, unknown"**, not finished: read the newest hand-back
file, or the state file when none is newer than the last spawn or resume.
The coordinator checks liveness of the open dispatches before it resumes or replaces the orchestrator.

## Relaying an owner's answer

**One writer at a time** (`owner.agentId` aside). Record only words the user typed in the coordinator's own session,
verbatim: never its summary, another agent's message or a guess.

- **No orchestrator running:** the coordinator writes them to `pendingDecisions[].answer` with `answeredAt` and
  `by: "user"` (a manual-gate outcome: to its item), then resumes or starts one, which first reads that entry and names
  it in its receipt.
- **Orchestrator running:** the coordinator writes nothing and sends the words. The orchestrator writes them to state
  (`pendingDecisions[].answer`, or the field the question was about) **before any other work**, and replies with where
  it wrote it (`D3 → state file`).

The coordinator re-sends only an answer that has no such receipt, after looking for it in the state file.

**G1 under a coordinator** (looks are then `agent-captured`).

1. The orchestrator writes `<artifactDir>/g1.md` (criteria, route plan, every open question with its default) and a
   `pendingDecisions` entry: `gate: "G1"`, that `artifact`, `default: null`. Then it hands back.
2. The coordinator shows the file **whole and unchanged**, and waits. An answer to part leaves the rest open.
3. The orchestrator judges each recorded or relayed answer itself. **If its host's rules do not let it treat one as
   the user's approval, it stops and hands back `forced`, naming the rule.**
4. The coordinator then **confirms that this orchestrator has ended** (`/resume` stops while the owner is alive),
   reports the refusal and offers `/resume` in the user's session, where the user's word is first-hand; unconfirmed, it
   says so and does not offer it. No way round step 3: no reworded brief, no claim to be the user, no new orchestrator
   for another answer.
