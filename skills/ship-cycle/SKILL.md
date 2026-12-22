---
name: ship-cycle
description: Orchestrator for a gated development lifecycle. Runs PREFLIGHT (branch guard, size tier, worktree isolation, overlay load, change-nature + risk classification, model/effort routing) then chains the stage skills sc-brainstorm → sc-design → sc-tdd → sc-implement → sc-review → sc-qa → sc-ship, enforcing gates and a loop cap via a per-cycle state file. Framework-agnostic via a project overlay. Triggers "ship it", "run the lifecycle", "ship-cycle", "design to PR"; also consult it before starting any code change, for the entry triage (does this request need a cycle?).
---

# ship-cycle — orchestrator

A thin control skill: it runs PREFLIGHT, then **chains one skill per stage** so each stays short and
actually gets followed. Everything project-specific comes from a **project overlay config**, never from
this plugin. Trigger: `/ship-cycle-devkit:ship-cycle add rate limiting to the login endpoint`

## Runtime & agent dependency (honest)

Runs on stock Claude Code via the `Task` tool. The stages name specialized roles (architect, critic,
security-reviewer, executor, …); where those subagent types exist they give real adversarial separation,
and otherwise a `general-purpose` agent briefed with that role's prompt from
`${CLAUDE_PLUGIN_ROOT}/prompts/` or the stage skill is weaker but holds.

## Delegate vs act inline (orchestrator)

Spawning a subagent isn't free — it boots, gets re-briefed and **re-reads** the files — so delegating a
trivial edit costs more than doing it inline. Delegate when it buys **independence** (sc-design's critic,
sc-review's lenses and sc-qa are separate agents — §core), **tier savings** (work mechanical enough that a
cheaper-tier executor beats the orchestrator's session-fixed model), **context hygiene** (hand off what
would otherwise dump into this long-lived context), or **parallelism**. Otherwise act inline: the line is
"does delegation buy something", not diff size — a small but context-heavy or high-stakes step can still
warrant a subagent.

## The core — what not to skip

These six are what the cycle is for. Each carries its reason rather than standing as an absolute, because a
rule whose rationale you understand generalizes to cases it never named. Dial ceremony around them
(§Tier S path); don't dial them.

1. **Independent review before any PR, and it has to come back clean.** A model cannot see its own mistakes
   from inside the context that made them, so the review catches what the author's own pass structurally
   cannot. Every finding gets a disposition: fixed here, or filed with a link (§core 5).
2. **Judge pass/fail from the real output** — the command's own exit status or a machine-readable report
   (surefire/JUnit XML, runner JSON), not scraped stdout. `cmd | grep | tail` returns the *tail's* status,
   so a failed build reads green. It runs the other way too: a check that **errored before reaching the
   thing under test** says nothing about it, so the states are passed / failed / **undetermined**, never
   two. Factual traps, not discipline problems — see sc-implement G5/G6.
3. **Test-first for logic, judgment elsewhere.** For anything with a contract — a function, an endpoint, a
   state machine — write the failing test first; it is the cheapest way to find out the contract is wrong.
   For layout, copy, config and most UI tweaks the meaningful verification is running the thing, so a
   red-then-green unit test is ceremony: verify by execution and say which you chose. When genuinely
   unclear, test-first costs little and settles it.
4. **Work on a feature branch; don't commit to a protected one.** Mechanical accident prevention,
   independent of how capable the model is.
5. **Stay in scope.** Unrelated work goes to a new branch. A real defect found outside the current scope —
   a latent bug, a dead code path, a data error — gets filed and left alone here: "found, filed, not fixed
   here". Silently dropping it is the failure mode this prevents; so is fixing it and growing the diff.
6. **Pass `model=` explicitly on every stage agent.** A specialized agent type (`quality-reviewer`,
   `security-reviewer`, …) carries its own default model that overrides your tier when you omit it — how a
   top-tier review quietly ends up on a cheap default. PREFLIGHT resolves tiers into `state.models` so each
   spawn copies a concrete value (§Stage 0.7).

Worktree isolation for parallel or cross-stack work and the baseline/regression split (§Stage 0.5) belong
with these: both are bookkeeping that judgment does not replace.

## Pipeline (one skill per stage)

| # | Stage skill | Produces | Gate |
|---|---|---|---|
| 0 | PREFLIGHT (this skill) | branch, **size tier**, worktree, overlay, model+effort routing, state | — |
| 1 | `sc-brainstorm` | agreed problem + acceptance criteria + **route plan** | G1 |
| 2 | `sc-design` | interfaces/boundaries + critic sign-off | G2/G3 |
| 3 | `sc-tdd` | failing tests for the change's logic (Red) | G4 |
| 4 | `sc-implement` | passing code in worktree isolation (Green) + build | G5/G6/G7/G7b |
| 5 | `sc-review` | multi-lens parallel review, 0 Critical/High | G8 |
| 6 | `sc-qa` | integration/E2E + seam contracts | G9 |
| 7 | `sc-ship` | docs + verify + PR + cleanup | G10–G13 |

This is the default map, not a required path. Which stages run is decided once, at G1, in the confirmed
**route plan** (§Route plan, `state.route`) — a config bump has no design to critique, a copy fix has no
logic to test first. A skipped stage records `gates.<G> = "n/a: <one-line reason>"`, a decision rather than
a drift, and distinguishable from a stage never reached. For every stage that does run, **its gate must
pass before the next stage starts; on failure, loop back per the gate table's "On failure" column.**
**Loop cap: 3 per gate** (tracked in *this cycle's* state file, not in your head) — beyond that, stop:
park the cycle and ask the user, who decides the next step, `sc-design` included (a route-skipped
`sc-design` then grows to `run`, §Route plan). This is the one cap rule; sc-implement's routes follow it
(§sc-implement — Route the implementer's status). Parking and resuming do not reset it
(§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Parking). A defect class seen twice gets a sweep instead of a
point fix, and the cap question also offers **reduce scope**; what happens when only Low findings remain is
there too: `${CLAUDE_PLUGIN_ROOT}/docs/convergence.md` (#163).

Between every stage, artifacts pass through the state-file handoff rule below.

## Asynchronous owner decisions

When a gate would wait on an absent owner, the orchestrator writes a `state.pendingDecisions[]` entry.
Record the question, options, default, artifact, askedAt and gate before proceeding; answers start null.
For owner agreement, the recorded default is the async exception; it cannot waive a failing check.

The gate may pass on that recorded default; all other gate conditions still apply and a failure wins.
Record `answer` only from the user's own turn, with `by: "user"` and `answeredAt`.
Equal to `default` closes the decision; different reopens sc-design for that decision only.
Changing a user-confirmed G1 decision or a G3 design rule after its gate (during implementation, review or a
fix round) auto-creates a `pendingDecisions` entry (`kind: "post-gate-change"`, `gate` G1 or G3, options = the
confirmed original and the proposed change, default = the confirmed original). The change is **not
implemented or kept** before the owner answers: the work continues on the original. An answer equal to
the default closes the entry; the proposed change as the answer reopens sc-design for that decision only
(the rule above). G8 cannot pass while such an entry is pending. Report it when raised, not afterwards (#150).
A loop-cap extension request is a pending decision: options `extend one round` / `stop`, default `stop`.
It also offers `reduce scope`, first after two rounds with new findings on one feature (convergence.md).
Its question states the round's estimated cost; an unanswered extension never authorizes another round.

Async mockup answers follow visual-check.md step 2, including its exception to prior `ownerPresent: false`.

## Budget routing

Only when overlay `budget` is set, show budget lines, the lens-merge map and the estimate at G1.
With no `budget`, G1 is unchanged. Cap-extension questions still state an estimate or `unknown`.

At PREFLIGHT copy overlay `budget` to `state.budget`; absent keys preserve today's behaviour.
Merge lenses over `maxLensAgents` as in sc-review; print the agent/checklist mapping at PREFLIGHT and G1.
No more than `maxConcurrentAgents` stage agents run at once: implementers, lenses and QA share this cap.
Queue excess agents; `env.maxConcurrentHeavy` remains the separate heavy-work limit (§heavy-work.md).
G1 routing shows estimated tokens per round for design and review from earlier cycles' cost readouts.
Without earlier cost data, show `unknown`, never invented; use the same estimate in cap-extension questions.
Per-stage token use comes from the host when exposed, else `unavailable` (§model-routing.md — Cost readout).
A later budget change appends a `route` log row; only raising a cap counts as cost growth.

## Route plan — which stages run, decided at G1

PREFLIGHT sets the size tier from the diff before the requirements exist; it has to, since brainstorm already
needs a model and an effort. Which stages the cycle owes is better decided once the criteria are agreed, so
sc-brainstorm ends G1 with a **route plan** beside them, the user confirms both in one answer, and it goes to
`state.route` with the `basis` it was judged on — `state.size`, `state.risk` and `state.nature` at that moment
(shape: `${CLAUDE_PLUGIN_ROOT}/docs/state-file.md`). Each stage reads `state.route` on entry instead of
re-deriving its own skip.

At G1, only the top-level orchestrator declares required sources, never a subagent.
Take them from the user's words or overlay `design.requiredSources`; record `state.requiredSources`.
The stage brief lists each source verbatim with its id.
Design docs consume sources at G2/G3; design deliverables (UI/visual outputs) consume them at G11.
Before judging the consuming gate, grep the stage agent's transcript for the skill invocation,
file read or URL fetch of `ref`; any run of that stage in this cycle counts.
Locate transcripts via `${CLAUDE_PLUGIN_ROOT}/docs/runtime-adapters.md`'s
host transcript row, including subagent files.
Use bounded `grep -n` on the tool name + ref for line numbers; never read whole lines (as in sc-retro).
The agent's own report ("I read X") is model output, never evidence.
`verified` requires both the tool-call record for `ref` and its successful result in the transcript.
Success means non-error content returned, or a skill invocation that loaded.
A failed, denied, empty or truncated-before-content result is `missing`.
Evidence cites the result line: `<transcript path>:<line>`.
Any `missing` source makes its consuming gate `undetermined`, never `pass`.
Re-dispatch the stage once naming the missing ids; count it as a loop of the consuming gate.
Use that gate's one cap rule; at the cap the user decides.
No transcript reachable (out-of-process agent or host without transcripts) → `unverifiable: <reason>`.
At G2/G3, park and ask the user; acceptance is in their own words (`by:"user"`), recorded in the gate log.
At G11, an unverifiable source becomes a pre-merge manual-gate item (`from:"G11"`).
Never mark a source `verified` without `evidence`.
This checks inputs were used; the cross-artifact check still checks agreement between artefacts.

- **Start from the tier** (§Stage 0.2, §Tier S path) and say where the plan departs from it: a stage added,
  the lenses and QA form chosen, a stage skipped with a one-line reason.
- **Below the tier only for ceremony stages, with a reason the user saw.** `sc-design` and `sc-qa` may be
  skipped; `sc-tdd` only when the change is layout, copy or config (§core 3, the same condition G4
  accepts), with the reason naming its execution-based verification. `sc-implement`, `sc-review` and
  `sc-ship` always run (the design-only route below is the one exception, and keeps `sc-ship`; with no code and
  no PR, its pre-PR floors have nothing to apply to). No route drops a §core outcome or a fail-closed floor: branch guard, the pre-PR
  independent review, real-output pass/fail, the conflict check, root-cause analysis before a defect fix,
  triage, the G7b boot smoke, a touched release smoke (§sc-qa). The stage reached records
  `gates.<G> = "n/a: route — <reason>"`, so G12 counts it like any other `n/a`.
- **A stage routed `run` runs** — it does not `n/a` itself, because the route already judged it; only a
  config `n/a` (`n/a: no <x> config`) still applies. Without a route, stages judge as before.
- **Effective lenses** = `state.route.lenses` ∪ the Tier S floor (security plus one lens matched to the
  nature, plus cold on a non-trivial change) ∪ every risk-matched lens ∪ the overlay `reviews` of every
  nature in the current `state.nature` (§sc-review). **QA form** names what sc-qa runs — full bring-up +
  seams, seams only, release smoke only.
- **Wave check (Tier L waved or multi-stack work)**: `state.route.waveCheck` is `"run"` by default and may
  be `"skip: <reason>"` — it is ceremony (agent count), so the route may dial it, and G8 still runs the full
  fleet when it is skipped (§`${CLAUDE_PLUGIN_ROOT}/docs/wave-check.md`).
The narrow async variant exception in visual-check.md step 2 also applies here.
- **UI natures**: the route may name the **live visual loop** inside `sc-implement` (the owner settles the
  looks on the running app; `${CLAUDE_PLUGIN_ROOT}/docs/visual-check.md`) and records whether the owner will
  be present as `state.route.ownerPresent` (only `true` permits an `owner-confirmed` visual check; a nature
  that grows to a UI nature re-asks it). Non-UI natures may set it later by asking — an unverifiable-from-diff
  `owner-decision` (§`${CLAUDE_PLUGIN_ROOT}/docs/unverifiable-from-diff.md`) grows it to `true` only on the
  owner's recorded answer, and never reverses a UI owner's explicit `false` for the visual loop.
  The loop is part
  of sc-implement, not a stage, so it is never skipped as one; the designer lens and its a11y floor join the
  lens floor for a UI nature and no route or Tier S drops them.
- **Code-host adapter, when it is not a ready CLI or MCP.** When `state.env.host.adapter` is `manual` or `rest`,
  or its status is not `ok`, the plan names the adapter sc-ship's PR step and sc-retro's filing will use
  (§Stage 0.7), so the user consents once at G1, not at G12. `rest` appears only as an opt-in the user picks.
- **Model and effort per stage, shown at G1.** PREFLIGHT resolved `state.models` and `state.effort`
  before the criteria existed; the route plan shows them, so the one G1 confirmation covers who runs each
  stage too. Each row carries the tier, the concrete model, the effort and a one-line reason tied to the
  cost of being wrong at that stage, written to `state.route.routing` (shape:
  `${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md` — Shown at G1). A risk upgrade that fired (schema,
  boundary, security) is named on its row, and a `securityReviewModel` pin on the review row. **A model
  below the stage's documented tier needs a stated reason**, like a skipped stage — "copied from an earlier
  cycle" is not one; on Tier S the reason is the Tier S path itself (`belowTier: "tier S path"`). Rows are
  keyed like `state.models` (`design` for `sc-design`), one per stage the route runs, brainstorm included; a
  skipped stage has no row until it grows to `run`, which adds and shows its row. With no overlay `tierMap`
  PREFLIGHT chose the models itself (§Stage 0.7), so the table also shows the tier → model mapping it used,
  recorded as `state.route.tierMap`; with a `tierMap` that field is `"overlay"`. A model or effort change
  after G1 re-shows the changed rows and logs a `route` row. Raising a row (a higher tier, or the same tier
  at higher effort) is growth, told to the user; anything else — a lower tier, lower effort, or a mix — is
  lowering, the one deliberate exception to growth-only below: it needs the user's re-confirmation, and
  declined, the confirmed row stays. A basis rise (below) also re-checks every `belowTier` reason and
  re-shows a risk upgrade it fires on its row. Each row names a `fallback` model (§`${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md`
  — Fallback model): on a usage limit or 429 the orchestrator prefers resuming the same agent (SendMessage),
  else switches to the fallback with no `belowTier` reason, logs a `route` row and tells the user; a resumed or
  replacement agent first reviews the existing uncommitted diff as unreviewed input (#146).
- **Growth only.** Once confirmed, a stage or lens can be added, never removed. Growth comes from: scope or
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
  it is a config `n/a` (`n/a: no <x> config`) — §sc-ship G12 and the G12 row below.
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
  (§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Gate log); remove a worktree PREFLIGHT created, unlinking
  shared dep stores first (§sc-ship G13 step 1); delete the branch, from the base, only if PREFLIGHT created
  it (`state.branchCreated`) and it has no commits beyond the base; delete the state file. A standalone skill
  ignores a terminal state file; the §core outcomes ride with that skill.
- **No route** (a cycle started before 0.3.13): stages decide from the tier and their own `n/a` as before;
  the reconcile does not reconstruct one.

## State-file handoff — inter-stage artifact passing

Every stage reads `state.artifactDir` and stores its artifacts there; resume reads the same path.
Keep design docs and critic rounds there across host reboots and scratch cleanup.

Each stage **writes its output to a file** (design doc, test results, review findings) under the run's
artifact dir; the next stage **reads that file**. The orchestrator passes only **pointers (paths)**, tracked
in state — it never carries a full artifact through its own context. This is plumbing (code + files), not an
LLM step: files carry artifacts whole, with no summarizing, token spend or drift, where a summarizing pass
can silently drop an unresolved critic objection, a gate blocker or failing evidence. Put a model in a
handoff only for a genuine transformation (extract acceptance criteria, reformat for the next tool), priced
for that transformation's difficulty.

## Epic coordination

For several independent goals, use §Work planning — several requests at once.

An epic runs a goal as serial cycles, one PR each; without `state.epic`, single-PR behaviour is unchanged.
In an epic, deliberately unfixed findings (G8 Low, QA, deferred design points) become carries with targets.
Carries never replace §core 5 issue filing for out-of-scope defects; those still get issues.
The coordinator only spawns orchestrators, relays owner questions and merges via the route's host adapter.
**One live owner per cycle, checked before you call it running** (#161, #162): record `state.owner` and
`state.dispatches`, ask the host whether the agent is alive, and spawn no second orchestrator for an item. An
orchestrator that is itself a subagent runs its children in the foreground and returns only at a hand-back point.
Rules, hand-back format and answer receipts: `${CLAUDE_PLUGIN_ROOT}/docs/cycle-ownership.md`.
It does not carry cycle state in its own context.
The next PR starts a fresh orchestrator from the epic file, archived gate log and `state.artifactDir`.
Do not resume the previous PR's orchestrator: it re-reads its whole context.
A forced mid-gate hand-back writes a `handoffs` entry with gate and stage in `notes`.
The fresh orchestrator resumes that cycle with normal resume reconcile; keep loop counts and caps.

Overlay `epic.stallMinutes` defaults to 60; copy it to the epic file's `stallMinutes` at G1.
Outside an epic use overlay `env.stallMinutes`, default 60.
Watch the active gate log mtime; idle longer than `stallMinutes` → check markers before waiting again.
Check agent completion notices, `implStatus`, worktree git state and PIDs; report findings to the user.
The watchdog never kills an agent or clears a gate by itself.

## Entry triage — does this request need a cycle?

The route plan decides *which* stages run, but only once a cycle has started; before it, nothing decided
*whether* to start one, and in practice code changes began outside the kit because the agent judged a cycle
unnecessary — skipping the very confirmation the route plan exists for. So before PREFLIGHT, classify the
request:

| class | what it is | decision |
|---|---|---|
| **code change** | anything that ends in a commit for review — however small | start a cycle (PREFLIGHT); Tier S is how a small one stays cheap, not a reason to skip |
| **design-only** | the result is a design document, not code | start a cycle and propose the design-only route at G1 (§Route plan) |
| **one stage's job** | review this branch, critique a design without a sign-off, a parity audit | that skill standalone — no cycle is started and cancelled |
| **question / research / writing** | an answer, an investigation, a text that is not a repo change | no cycle |

**For the first three classes, say the decision in one line before acting**, so the user can override it:
`triage: <class> → <cycle|standalone <skill>|no cycle> — <reason>`. Never a silent skip: "no cycle" for a code change needs the
user's own say-so. A question, a status check or an approval gets its answer and no triage line, and a request that turns into a code change mid-answer is re-triaged. A cycle already
active on this branch is continued, not re-triaged, and an answer to a question you asked is not a new request.
Triage runs when this skill is loaded — on its triggers, or on any code-change request it is consulted for;
the hook below asks for it on every prompt.

Two paths slip past a request-level check. **Delegated edits:**
handing code edits to a subagent is a code change — triage (and PREFLIGHT) runs before the dispatch, never
after; "the kit is always the full cycle" is false (the route plan and Tier S size it), so don't say it.
**Late entry.** Work already started outside a cycle is — the user's choice, asked in one line — either stopped and restarted at PREFLIGHT, or adopted with
its G4 gate-log row recorded as `post-hoc` (result `pass`, evidence
`post-hoc: Red not observed before code · <sha or tests>`; §`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` Gate
log) — never adopted silently, and never a hand-written state file or a G4 that claims a Red that was not
seen.

**Auto-start, opt-in.** With `SHIP_CYCLE_AUTOSTART=on` the plugin's hook (`hooks/prompt-triage.cjs`) adds this
triage instruction once at session start and after a compaction, and a short reminder on each prompt the user
typed; it is silent otherwise, echoes nothing and decides nothing. It is registered for every plugin user, so node starts on each prompt even when it stays silent (§`${CLAUDE_PLUGIN_ROOT}/docs/runtime-adapters.md` — Prompt triage hook).

## Work planning — several requests at once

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

## Stage 0 — PREFLIGHT

(`§Stage 0.N` elsewhere in the kit means PREFLIGHT list item N.)

**Resuming** (a mid-pipeline state file for this branch): skip init and run the **resume reconcile**
first; it prints its mismatches, appends to `state.reconcile`, and picks the stage to continue from.
Inference only lowers — it may move the stage earlier or clear a `pass`, never record one. A **parked** file
is not resumed by a new goal: ask "resume or replace?" (`/resume` is the explicit resume). Rules:
`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Resume reconcile, Resume and selection.

1. **Branch guard**: if on a protected branch (overlay `vcs.protectedBranches`), create `feature/*`|`fix/*`
   and record `state.branchCreated = true` (false when the cycle started on an existing branch).
   A detached HEAD (empty `git branch --show-current`) has no cycle key — refuse and ask for a named
   branch, since state is keyed by branch.
2. **Change-size tier (S/M/L), then worktree isolation.** Pick the tier first and out loud — it is the dial
   every later stage reads, and leaving it implicit is how a one-line fix pays Tier-L ceremony. Record it
   as `state.size`; for **S** record the corroborating sites in `state.sizeEvidence: ["path:line", ...]`. S
   with fewer than two recorded sites is M: the party benefiting from S certifies it, so the evidence is
   the check. Print it here and with the routing (§Stage 0.7).

   | tier | what it is | what it gets |
   |---|---|---|
   | **S** | a single expression / constant / comment whose cause is already corroborated by **≥2 independent code sites**, with no runtime-behaviour ambiguity | branch, no worktree; inline self-verification; no verification fleet, except ≥1 independent refuter for a surviving Critical/High; security lens + one lens matched to the nature; release smoke if `appliesTo` is touched; conflict check; PR |
   | **M** | one module, one stack | worktree only if something else earns it; 1–2 lenses/verifiers |
   | **L** | multi-file, cross-stack, security-sensitive, or a migration | the full set — every stage, full lens breadth, QA (a route may skip a ceremony stage or the wave check with a reason, §Route plan) |

   The tier is the starting point; the route plan at G1 (§Route plan) makes the per-stage call.
   Tier S is a claim about evidence, not diff size. Re-classification is **monotonic**, like risk (step 6):
   a tier that turns out bigger moves up and adds the ceremony back, never down to retire a stage you
   already owe.

   Then **worktree isolation (conditional)**: create one for work split across stacks or run by parallel
   implementers, where `git worktree add ../<repo>-<branch> -b <branch>` keeps them from colliding; a
   single-track sequential change needs only a feature branch. Record the path. When several
   worktrees share a dep store (overlay `env.sharedNodeModules`), **record how the link was made** (`ln -s`,
   `cmd /c mklink /J`, pnpm hardlink store): every link is a path by which a recursive delete reaches the
   store and wipes it for every other worktree, and sc-ship's G13 sweep must find it again. Removal,
   `prune`, leftover directories and a stale `index.lock` from a timed-out add each have an order a
   recursive delete gets wrong — see `${CLAUDE_PLUGIN_ROOT}/docs/worktree-recovery.md`.
3. **Load overlay**: read `${CLAUDE_PROJECT_DIR}/<projectConfig>` (plugin setting; default
   `.claude/ship-cycle.config.json`). Absent → built-in heuristics + log "defaults in use". A
   `releaseChecklist` item with `when.release: true` but no `vcs.releaseBranch` never matches: say so.
   Malformed →
   **fail closed**: stop and report, rather than running on defaults the operator didn't choose. One
   carve-out: a file that parses whose only problem is a schema-invalid `env` block — an opportunistic cost
   knob whose fallback is "spin up fresh" (see sc-qa) — emits `SC-DEGRADE-ENV` naming the section and
   fallback, ignores `env`, and continues. `env` alone, because it cannot touch a correctness floor. Say both
   fallbacks: spin up fresh; and, only if the raw `env` had `heavyLock`/`maxConcurrentHeavy`, the lock
   and `heavyHeadroomMB` are gone, so run heavy work sequentially, one job at a time (`${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md`).
   With `env.heavyLock` / `maxConcurrentHeavy` set, tag heavy work (full suite, release build, device QA) and
   queue one-shot jobs under the lock (long-lived ones go by headroom), and paste the lock path, slots, wait bound and the overlay's worker caps into
   every agent prompt that may run it — subagents do not inherit the rule; see that doc.
   At PREFLIGHT write `state.artifactDir` using the default or accepted override (§state-file.md — Shape).
4. **Classify change nature**: map changed paths via overlay `changeNature` (overlapping globs →
   most-specific wins; docs/i18n-only diffs prefer the docs rule) and print the resolved routing so it is
   auditable. Not one-shot: a later stage finding the change touches a stack the diff missed —
   a "mobile-only" change needing a new backend endpoint — re-runs it and the routing, updates state and
   adds the missing implementer axis. Scope growing at the design gate is normal.
   Classification also sets **G7b applicability**: a nature declaring overlay `bootCheck` has a loadable
   application context, so G7b (sc-implement) runs the boot smoke on its non-inert changes. A
   context-bearing nature with no `bootCheck` gets a one-line prompt each cycle and G7b degrades to a manual
   checklist — undeclared never silently means "no boot floor".
   It also sets **release-smoke applicability**: a changed path matching a nature's `releaseSmoke.appliesTo`
   requires G9's release-artifact smoke (§sc-qa Release-artifact smoke).
5. **Capture a test baseline** so "no new failures" is mechanical rather than a judgment call: run the
   nature's suite on the **base commit once** and record the pass/fail set in `state.baseline`. G6/G9 diff
   against it — a failure already there is not a regression, only a new one blocks — sparing later stages
   from re-deriving "mine or pre-existing?". If the suite reaches a datastore outside its own throwaway one, run
   the datastore check first (§sc-qa — Write targets, #167).
   `baseline.source` is `local` (default), `ci` (the base commit's CI report ingested into `failing`) or
   `ci-status-only` (green run, no report: **every failure blocks unless its suite was rechecked**);
   `baseline.run` records the run. Rules and trade-offs: `${CLAUDE_PLUGIN_ROOT}/docs/test-baseline.md`.
   Where a nature declares `coverage`, measure it on the base too — locally if it can run here, even under a
   CI source — into `baseline.coverage[<nature>]` (§sc-implement G6).
   `baseline.unrunnableHere` records suites this environment **cannot start at all** (no database
   reachable, a service absent, a sandbox policy refusing it): neither a failure to diff against nor
   something that counts as passed. It is pre-committed against the base commit, may only shrink, and
   satisfies no acceptance criterion — evidence rules, the started-and-failed vs.
   could-not-start boundary and inheritance are in `${CLAUDE_PLUGIN_ROOT}/docs/test-baseline.md`.
   Skip the baseline only on **Tier S**, where `unrunnableHere` is then *absent, not empty*. A Tier S run
   that meets a suite it cannot start re-tiers upward to M (monotonic) and captures the baseline; it never
   mints a quarantine mid-cycle.
6. **Classify risk** (for model routing). The label dials ceremony only — the model tier and which role is
   upgraded — never an outcome: verification, fresh-eyes review and the fail-closed floors run regardless.
   Not one-shot, mirroring step 4: a later stage revealing a higher-stakes axis (a token lifetime, a
   migration, an API contract) re-classifies and re-resolves routing, monotonically.
7. **Resolve per-stage models *and effort* now (not per-spawn)**: resolve each stage's tier → a concrete
   model via overlay `modelRouting.tierMap` (base pyramid + any risk upgrade; with no `tierMap`, through a
   tier → model mapping chosen here from the host's models, the same one for every stage, which G1 shows
   for confirmation) and its work-kind → an effort
   level via `effortMap`, scaled by `state.size` (§Effort). Write both to state and print them with the
   size tier, e.g. `size=S · review→sonnet/medium, implement→sonnet/low`; record which risk upgrades fired
   in `telemetry.upgrades`. Every stage then spawns with `state.models[<stage>]` and `state.effort[<stage>]`
   (§core 6). G1 shows the same values per stage in the route plan, each with its reason, for the user to
   confirm (§Route plan).
   **Routing guard**: a security review routed to a model that refuses security analysis silently no-ops, so
   where overlay `modelRouting.securityReviewModel` is set the `security`/`authz` lenses use it over their
   tier-resolved model — record it as `models["review.security"]` for sc-review, and when the pin differs
   print `SC-ROUTE-AVOID: security-lens <tier-model>→<securityReviewModel>`.
   On Tier L also resolve the wave check's reviewer — mid tier, `medium` — as `models["review.wave"]` and
   `effort["review.wave"]` (§`${CLAUDE_PLUGIN_ROOT}/docs/wave-check.md`), and resolve them then when a cycle
   grows to Tier L later (§Stage 0.2, Stage 0.4).
   **Resolve the code-host adapter.** The kit needs five capabilities from the code host: open a PR, poll
   `mergeable`, merge, read the merge back (merged + merge sha), and create/list issues. Resolve which adapter
   provides them, first match wins: (1) overlay `vcs.hostAdapter` if set; (2) a host CLI on PATH (`gh`,
   `glab`) whose auth check passes; (3) a connected MCP server exposing PR tools; (4) `manual`. Record
   `state.env.host` as `{ "adapter": "cli:gh|cli:glab|mcp:<server>|rest|manual", "status": "ok|unauthenticated|unavailable" }`.
   Not `ok` is not a stop and `manual` is the default fallback: sc-ship prints the PR/issue body and the exact
   steps for the user to open by hand and reports the PR as not opened. `rest`, the host API with a token from
   `git credential fill`, is an opt-in alternative used only with the user's consent given at G1; the
   credential stays in memory: never print or log the token.
8. **Init state**: write this cycle's `.claude/ship-cycle/<branch-slug>.json` with everything resolved above
   plus `owner`, an empty `dispatches` and `telemetry`, an empty `reviewJobs` and `gitFreeze` inactive, and create its gate log
   `<branch-slug>.log.md` beside it with the first stage's `enter` row — archiving any log a replaced state
   file left behind first (§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Gate log). Migrate a legacy bare state
   file for this branch first if one exists, and refuse if the target already belongs to a different
   `branch` (§State).
   **Every cycle knows who runs it (#161):** write each stage agent to `state.dispatches` when you spawn it, and before you
   say that work is running, or wait on it, check that the agent is alive and its artifact exists — a recent log row
   is not proof. Idle past `env.stallMinutes` (default 60) → check, then report
   (`${CLAUDE_PLUGIN_ROOT}/docs/cycle-ownership.md`).
9. **Sibling guard check** (after init, so no item is renumbered). A *sibling* is a PR on `vcs.defaultBase`,
   open, or merged after this branch's merge-base and not in HEAD's history, listed through the code-host
   adapter. It *overlaps* when it changes a guard file whose `covers` globs match this diff. Guard files
   come from overlay `vcs.guardTests` (`[{ match, covers }]`); absent, they are snapshot/golden globs
   (`**/__snapshots__/**`, `**/*.snap`, `**/goldens/**`) and files named `*ratchet*` or `*allowlist*`,
   covering the paths of the guard file's own changeNature. Run it here, on entering sc-review (before G8)
   and again at G12; append one `state.siblingGuards[]` entry per run. G8 cannot pass while a merged
   overlapping sibling is not in HEAD's history: rebase first; the new tree re-runs G5–G7 through
   `gateTrees`; an open overlapping sibling needs a recorded `reason` and a PR-body warning (merge order).
   G12 always re-runs: a sibling merged since the G8 check with an overlap fails G12 (its existing merge
   base + resolve + re-verify). Host adapter not `ok`, or `manual` → `outcome: "unchecked: host <status>"`,
   a pre-merge manual-gate item at G12, never `none`; a rebase is not a failure and adds no `loops`
   increment, and a red after it loops under its own gate. A check counts for its gate only at that gate on
   the current `baseSha`. It complements sc-ship's textual sibling probe and does not replace it.
   A check is `checked` only after the adapter enumerates open PRs, PRs merged after the merge-base,
   and each PR’s changed files completely (all pages).
   Missing operations, a failed query, or incomplete/paginated-but-unfinished results
   produce `unchecked: <reason>`, even when `state.env.host.status` is `ok`.
   Store that result at check level, even with no siblings. An unchecked G12 or pre-merge recheck
   puts a pre-merge manual-gate item
   from `"G12"`, `closableBy: "agent"`: "check sibling guard tests".
   Sibling-guard origins derive `closableBy: "agent"` unconditionally; enumeration is required for `passed`.
   It is `passed` only by a later `siblingGuards` entry with check-level `outcome: "checked"`
   on the current `baseSha` and no unresolved overlap. The agent records that entry (`at`, `baseSha`),
   command, exit code and capture, with the usual `manual-gate` gate-log row (§sc-ship).
   If the host can never enumerate, the user may set it to `waived`
   naming the id in their own words. Refresh this item at G12 and the pre-merge recheck.
   Re-run the check right before merge, including a resume continuing at or before merge;
   a new merged overlap fails G12 under the same rule above.

## State (real, not a metaphor)

**One state file per cycle**, keyed by the feature branch: `.claude/ship-cycle/<branch-slug>.json`
(slug = branch with `/` → `-`). It lives in the cycle's own working directory — its worktree if PREFLIGHT
created one, else the main checkout — so concurrent cycles never clobber a shared file and each owns its
`loops`. It carries `goal`/`branch`/`stage`/`gates`/`loops`, the PREFLIGHT results (`nature`, `risk`,
`size`, `baseline`, `models`, `effort`), the G1 `route`, `coverage`, `reviewJobs`, `gitFreeze`, `parked`,
`reconcile` and `telemetry`; the full shape, stage values, naming, collision guard, resume/selection,
parking, the resume reconcile and legacy migration are in `${CLAUDE_PLUGIN_ROOT}/docs/state-file.md`.
Write it at every transition; read this cycle's file at PREFLIGHT to **resume** and to enforce **its** loop
cap, rather than counting loops in your head. **Every gate value or stage change also appends one row to the
append-only gate log** `<branch-slug>.log.md` in the host's state dir — never rewritten, archived at G13,
never authoritative over the state (§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Gate log).

**Park on request, from any stage** — `stage = "parked"` with `parked = {reason, resumeStage, at, holds}`;
never with a live-tree freeze, and never with a live job or freeze that `holds` does not name
(§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Parking).

**Retro, on offer only.** After a `failed` or `cancelled` end, offer `sc-retro` (after G13 sc-ship
offers it); it reads the log and transcript afterwards and is never a gate.

**One exception to per-cycle isolation: `gitFreeze` describes a repo-wide hazard.** `git worktree add /
remove / prune` and an `index.lock` recovery reach outside the cycle that runs them, and `prune` is
repo-scoped. Before any of those, scan **every** `.claude/ship-cycle/*.json` in this working directory for
an active `gitFreeze` or a `running`/`launching` `reviewJobs` entry — parked cycles included (a parked freeze has one
release valve, §`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Parking) — and treat another cycle's freeze as binding
(§sc-review — Git-write freeze).

## Gate criteria

| Gate | Pass condition | On failure |
|---|---|---|
| G1 | acceptance criteria stated verifiably + **route plan**, user-agreed together; only with overlay `budget`: budget values, lens merge and design/review round estimates shown (§Budget routing) | re-brainstorm |
| G2/G3 | interfaces specified + 0 unresolved critic objections + cross-artifact check `clear` or `n/a`; required sources missing → `undetermined`, never `pass` (§Route plan) | re-design |
| G4 | failing tests exist for the change's logic (Red evidence) — or, for layout/copy/config, the execution-based verification is named instead (§core 3); every `state.reviewFocus` entry pinned (test or named `n/a`) | reject |
| G5 | build succeeds + new tests pass (Green), read from a fresh `state.testReports` entry per nature on an unchanged tree (§sc-implement); a nature whose suites are all unrunnable here, or a non-empty `deferred` id list → `checklist` + cross-artifact check `clear` or `n/a` | build-fixer, red-gate protocol |
| G6 | no failures **new vs `state.baseline`**, from a fresh `state.testReports` entry per nature (`unrunnableHere` suites are neither pass nor regression; `baseline.flaky` cases are not exempt; under `ci-status-only` every failure blocks unless its suite is in `run.rechecked`); core coverage from the **report** clears its floor, or `"n/a: no coverage config"`; ci-deferred coverage or a deferred test-report nature / id list → `checklist` (§sc-implement G6) | debugger → sc-implement, red-gate protocol (undetermined → fix the coverage run) |
| G7 | (if an artifact ships) real build succeeds | build-fixer, red-gate protocol |
| G7b | (if the nature declares `bootCheck`) full-context **eager** boot/context-load smoke passes on a non-inert change | build-fixer, red-gate protocol (env can't load → checklist) |
| G8 | 0 Critical/High (authz, paywall, anemic, N+1); every finding has a disposition (fixed-here / filed `#NN`); every `state.unverifiable` item dispositioned; no pending `post-gate-change` decision; no `reviewJobs` entry still `running`/`launching`, `gitFreeze` released; no merged overlapping sibling guard PR outside HEAD's history (§Stage 0.9); UI → designer passes | → sc-implement (design flaw → sc-design) |
| G9 | 0 new defects in integration/E2E vs `state.baseline` (ignoring `unrunnableHere`; `flaky` not exempt; under `ci-status-only` every defect blocks unless its suite is in `run.rechecked`); seams reproduced; ITs that **can** run here actually ran; release-artifact smoke when `appliesTo` is touched (§sc-qa Release-artifact smoke); write-blocked flows as sole criterion coverage → `degrade`; flagged OFF==base required: difference → `fail`, cannot run → `degrade` (§sc-qa) | → sc-implement, red-gate protocol |
| G10 | docs matching the change exist + cross-artifact check `clear` or `n/a` (§`${CLAUDE_PLUGIN_ROOT}/docs/cross-artifact-check.md`) | writer (a hit outside the docs globs → sc-implement) |
| G11 | every claim mapped 1:1 to a test/build/QA log or qualifying `deferred-until-flag-on` ledger item; a UI nature's looks → `state.visualCheck`: appearance only; not stale; `ownerPresent` true (owner-confirmed on a profile; otherwise the pre-merge manual gate), except: `owner-confirmed` without `ownerPresent: true` only when the owner's answer is a top-level user turn naming one of the labelled async variants recorded as a `pendingDecisions` artifact; profile, staleness and restore rules still apply. required sources missing → `undetermined`, never `pass` (§Route plan) | rework |
| G12 | build+test+review+QA passed, and every matched overlay `releaseChecklist` item ran green or (`manual`) is on the pre-merge manual gate — a `degrade` G9 / `checklist` G5, G6 or G7b counts **only** when its deferred check is a qualifying flag-on ledger item recorded in the ledger in this PR's diff (`deferred-until-flag-on`), or its item is on the pre-merge manual gate with its reason (required for every other deferral, including a `deferred` release smoke), and an `"n/a: <reason>"` gate counts with its reason carried to the PR body (not a whole-stage G2/G3, G4 or G9 `n/a` whose route entry is `run`, unless it is a config `n/a`); sibling guards re-checked at G12 (§Stage 0.9); sibling guards also re-checked right before merge and on a resume continuing at or before merge; **branch merges cleanly into** overlay `vcs.defaultBase` (merge-tree probe + host `mergeable`); PR body's **Gate summary** matches a fresh render from state + log, re-checked right before merge; the merge then waits for every pre-merge manual-gate item `passed` or `waived` on the current tree, and a failed item fails the gate it came from, under that gate's loop cap (§sc-ship); on a design-only route the whole condition is replaced by the document sign-off accepted in the user's words (§`${CLAUDE_PLUGIN_ROOT}/docs/design-only-route.md`); flip PR clears every ledger item: evidenced `passed` or user-only `waived`; any `open` fails (§sc-ship); Epic: Every carry targeting this PR must be `fixed` with evidence in this diff, `retargeted` to a later plan item with a reason, or `filed` with an issue link; any still `open` fails G12. Failure wins. At the final plan item's G12 no carry may remain `open` or target a later item; each must be fixed or filed. Retarget only to a later plan item whose status is `planned` or `active`; never `dropped` or `merged`. Before dropping a plan item, resolve every carry targeting it: fix, retarget to an eligible item, or file. The final plan item is the last item not `dropped`. | merge base + resolve, re-verify |
| G13 | merged branch deleted (local + remote); feature worktree removed if created (**linked dep stores unlinked first**, never deleted through); cycle state file deleted; gate log archived, not deleted; base synced; on a design-only route a kept docs branch is not deleted and a worktree holding uncommitted sign-off docs is not removed; epic first: append handoff with archive destination, artifactDir + ≤10 lines of notes, mark merged, advance current; only then archive/remove worktrees/delete state, then stop | — |

**Red-gate protocol** — every build-fixer or debugger the "On failure" column sends reproduces first, then
tests one evidenced hypothesis per minimal change and records each in `state.debug`; fix rounds count
as #87 says, and three rejected on one failure inside a round route as `BLOCKED` (design defect) — no
second cap, under the one cap rule
(§`${CLAUDE_PLUGIN_ROOT}/docs/red-gate.md`).

## Model routing (resolved at PREFLIGHT)

Assign models by **cost-of-being-wrong × cost-of-verification**, not by role name: *high* on design and
security/quality review, *mid* on implement/QA, *low* on docs/style/plumbing, with a high-risk change
bumping the single matching role to *top*. Overlay `modelRouting.tierMap` turns tiers into concrete models
and `effortMap` does the same for effort; PREFLIGHT resolves both into state (§Stage 0.7) and every spawn
passes them explicitly (§core 6). Without a `tierMap`, PREFLIGHT chooses the mapping and G1 shows it for
confirmation (§Route plan); without an `effortMap`, effort levels are advisory only. The rationale, the
security-refusing-model guard, the bigger levers, the small-but-high-stakes exception and the post-run
**cost readout** are in `${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md`; PREFLIGHT needs the effort table
inline.

### Effort — on the judgment/mechanics axis, not on stage names

| effort | work |
|---|---|
| **xhigh** | design; the final adversarial review/critique — **Tier L only** |
| **high** | **root-cause analysis** (§sc-brainstorm); **triage** (fix-here / file-and-link — §sc-review); Tier M review; the G11 evidence mapping |
| **medium** | Tier S review; the wave check (§sc-implement); test design (sc-tdd); QA exploration; the edit itself when it is a multi-file refactor |
| **low** | worktree/branch setup, grep and file discovery, commit/push/PR, running tests, docs, manifest re-pinning, schema/XML validation, one-line edits |

Every stage gets an entry in `state.effort`: `brainstorm` and `qa` follow the size tier, `tdd` is
`medium`, `implement` inherits the tier, `review` scales with it, `ship` is `low` except its G11 evidence
mapping. **Root-cause analysis and triage are never dialed down**: they sit at `high` on a Tier S
change as much as a Tier L one, because they are outcomes rather than ceremony.

## Tier S path (the lightweight path)

On **Tier S** (§Stage 0.2) brainstorm/design/review collapse into one check, heavy suites give way to
self-tests/link checks, and model tiers and effort drop with them. The security lens stays even at
one-lens breadth — its `securityReviewModel` pin means nothing if the lens can be dialed away. Build/test
verification, the pre-PR review, root-cause analysis, triage and the conflict check still run — and the
release-artifact smoke when the diff touches a nature's `releaseSmoke.appliesTo` (§sc-qa). With no
sc-design, sc-tdd writes the review focus itself, at most two entries
(§`${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md` — Tier S and route skips).

**The bright line — dial ceremony, never an outcome.** *Ceremony* (dialable by size tier and risk): stage
count, model tier and effort level, worktree-or-not **on a single-track change**, lens breadth,
verifier/agent count, bake-off-or-not (§`${CLAUDE_PLUGIN_ROOT}/docs/bake-off.md`), QA-skip-for-trivial,
test-harness form. *Outcomes* (never dialed, for a typo fix and
an auth change alike): the six in §core; the fail-closed floors (security/data/contract); root-cause
analysis before any defect fix; the pre-PR conflict check (G12); and the git-write freeze while an
out-of-process reviewer reads the branch (§sc-review — a badly-timed `commit`/`checkout` can hang the reader
for an hour, and Tier S does not exempt you from waiting); and, for a UI nature, the accessibility floor —
the designer lens or at least its a11y checklist (§`${CLAUDE_PLUGIN_ROOT}/docs/visual-check.md`). When
unsure which side something is on, it is an outcome.

Root-cause analysis, triage and the conflict check are the cheapest stages and the first a right-sizing
pass reaches for. They are also where the cycle earns its keep: they stop you implementing a misdiagnosed
request, shipping a false positive or finding a conflict post-PR.
