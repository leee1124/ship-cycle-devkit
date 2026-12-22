---
name: sc-implement
description: Stage 4 of ship-cycle. Implement minimal code to pass the failing tests (TDD Green), refactor, and update docs in the same change — inside git worktree isolation so stack-split implementers (backend/web/mobile) can run in parallel without collisions. Runs tests and build.
---

# sc-implement — Green + build (Stage 4)

On a design-only route (`state.route.kind = "design-only"`) this stage is never entered: the orchestrator
records G5–G7b `n/a: route — design-only route` (`${CLAUDE_PLUGIN_ROOT}/docs/design-only-route.md`).

Make the failing tests pass with the **minimum** code, then refactor. Update docs in the same change. Where
§core 3 chose execution-based verification over test-first — a layout, copy or config change arriving with
no failing tests — implement it and run that named verification instead; the rest of the stage is unchanged.

## Worktree isolation (when it earns its keep)
If PREFLIGHT created a worktree (`state.worktreePath`) — i.e. this is stack-split or parallel work — do
the implementation there so it never touches the main checkout. For single-track work, no worktree was
created and the feature branch is enough. When the codebase is **split by stack**, give each stack its
own isolation:
- Spawn each stack's implementer as a separate agent with **`isolation: worktree`** so backend / web /
  mobile edit in **parallel without collisions**.
- Independent stacks → parallel. If the front end depends on a back-end API, settle that **contract
  first**, then parallelize.
- **Never `git stash` in a worktree (#168).** All worktrees of a repository share one stash list, so a `pop` or
  `apply` can bring in another branch's work. To set changes aside, make a temporary commit on the feature branch
  (when the brief allows commits) or write `git diff --binary HEAD` to a patch file in `state.artifactDir`; list
  untracked files, which that diff leaves out. Every implementer brief says this.
- Never remove a worktree recorded as a `reviewJobs[].snapshot`, and check `state.gitFreeze.active` first
  — an external reviewer may be mid-read on it (§sc-review).
- After merge, clean up worktrees: run **sc-ship G13 step 1's link sweep first — always, not only when
  `env.sharedNodeModules` is set**, since links also arrive via `npm link`, monorepo layouts and a manual
  `mklink` — then `git worktree remove --force <path>`.

## Large cross-cutting change — waved execution (single stack)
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

## Implement (executor — fresh context)
Give the implementer **only the plan, the failing tests (or the named execution-based verification), and
the conventions** (not the whole prior conversation) to avoid context contamination. The stack prompt templates —
`${CLAUDE_PLUGIN_ROOT}/prompts/impl-backend.md` · `impl-web.md` · `impl-mobile.md` — are **reference, not
required reading: invoke one when the tier warrants it** (Tier M/L, or any stack you haven't briefed an
implementer on before) and skip it on Tier S, where the brief is a one-liner and loading a 60-line template
costs more than it carries. Adapt to your stack.
Follow the engineering constitution (`${CLAUDE_PLUGIN_ROOT}/docs/engineering-constitution.md`):
authz from the principal only, DTOs not entities, whitelist validation, no N+1, no swallowed exceptions.
Every brief — template or one-liner, and every build-fixer, debugger or wave agent that changes code —
ends with the report block from `${CLAUDE_PLUGIN_ROOT}/docs/impl-status.md`, the one place the status
vocabulary is defined.

## Route the implementer's status
Read the report's **Status**, **Changed**, **Concerns**, **Commands run** and **Not verified** lines before
anything else (vocabulary: `${CLAUDE_PLUGIN_ROOT}/docs/impl-status.md`). **Not verified** applies to every
status: each item is covered later (its `coveredBy` records the gate or command) or stays open and is
never claimed. Then route:

<!-- impl-status-routing -->
| Status (reason) | Route |
|---|---|
| `DONE` | → G5, which runs its own commands; **Not verified** items run there or stay unclaimed |
| `DONE_WITH_CONCERNS` | fix round by default (a test-vs-design conflict → ruling); skip only with a recorded reason it is not correctness/scope |
| `NEEDS_CONTEXT` | find the fact (repo, contract, user) → re-dispatch; unobtainable or 3 fetches → stop |
| `BLOCKED` (missing context) | as `NEEDS_CONTEXT` |
| `BLOCKED` (reasoning limit) | fresh agent one tier up via `tierMap`; top tier → split; unsplittable → stop |
| `BLOCKED` (too large) | split into smaller dispatches, each with its own report; unsplittable → sc-design |
| `BLOCKED` (design defect) | → sc-design; counts toward the loop cap; at the cap the user decides |
| `BLOCKED` (test contradicts design) | a ruling in `state.rulings` (below); never a fix round |
| `BLOCKED` (no report) | resume once (else fresh + handoff); unknown → missing context once, then stop |

A fix that adds structure (§`${CLAUDE_PLUGIN_ROOT}/docs/red-gate.md` — A fix that adds structure goes to
sc-design first) is reported as `BLOCKED` (design defect), not made.
<!-- /impl-status-routing -->

- **Never re-dispatch unchanged.** Every re-dispatch changes at least one of: the brief's context, the
  model tier, the scope (a split), or the plan (a ruling from sc-design). Name the change in the telemetry
  entry; a retry you cannot name a change for is not a route.
- **Failure-driven re-dispatches count.** A re-dispatch after a reasoning limit, a too-large brief, a
  design defect, no report, or a fix round increments `loops[G]` for the gate whose loop-back dispatched
  this round (G5…G11; G5 on a first dispatch) — once per gate loop-back: the implement round a G8/G9
  loop-back triggers is that same loop, not a second increment; only a further failure inside the round
  adds one. A split increments the parent's counter once, not per child.
- **Context fetches have their own cap.** A `NEEDS_CONTEXT` / missing-context re-dispatch does not count
  against `loops[G]`; it has its own per-brief cap of 3 (count the brief's `telemetry.implStatus` entries
  with the same `brief` identifier: status `NEEDS_CONTEXT`, reason `missing context`,
  or reason `test contradicts design`), then stop and ask the user.
- **A test that contradicts the design is a ruling, not a failure.** The report names the test, the design
  clause and the conflict (so does a `DONE_WITH_CONCERNS` whose concern is one). The implementer never edits
  the contradicted assertion and the orchestrator never sends it to a generic fix round: it appends a
  `state.rulings[]` entry (`R<n>`, `kind: "test-vs-design"`); the user rules (`by: "user"`) when the test or
  the clause traces to a G1 acceptance criterion, or the test is outside the change's natures; otherwise the
  orchestrator. `design` wins → re-dispatch; its brief carries the ruling id, only the named assertion may
  change and the edit cites the design clause in a comment. That re-dispatch does not count toward
  `loops[G]` but shares the per-brief context-fetch cap of 3. `test` wins → sc-design, counted like
  `BLOCKED` (design defect); at the cap the user decides. A second contradiction on the same test → the
  user rules. Before reusing a ruling, apply the cited-premise freshness check against its `tree`
  (§state-file — `rulings`); changed premises need a superseding ruling.
- **Stop, never loop.** When the fact is unobtainable, the brief is unsplittable at the top tier, the
  kind of block cannot be determined, or either cap is reached: stop, park the cycle
  (§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Parking) and ask the user, or route to sc-design when the
  plan itself is in question before any cap. At a cap the user decides — the one cap rule
  (§ship-cycle — Loop cap); a design defect at the cap gets no extra sc-design round.
- **Stronger model = resolve, don't name.** Step one tier up from the brief's **current** tier — the
  latest non-null `tier` in its `telemetry.implStatus` entries, else the tier `state.models['implement']`
  was resolved from — resolve that tier through overlay `modelRouting.tierMap`, and pass the model and
  `state.effort['implement']` explicitly (§core 6). Already at the top tier, or no `tierMap` to resolve
  through → split instead.
- **A tier-up re-dispatch is always a fresh agent** with the written handoff (the brief, the last report,
  the open findings and what was already tried); a resumed agent keeps its own model.
- **Resume early, then hand off (same tier only).** Same-tier fix rounds 1 and 2 resume the same
  implementer (its context is intact). From round 3 — or earlier when it reports context strain as a
  concern, or the host cannot message a live agent — dispatch a fresh one with a written handoff.
- **A dead or limit-stopped implementer (#146).** On a usage limit/429 the agent may leave an uncommitted
  partial diff. The resumed or replacement agent's brief states: "the existing uncommitted diff is
  unreviewed input; verify it (read it, run its tests) before building on it." The orchestrator logs the
  `route` row and tells the user (§`${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md` — Fallback model).
- **Concerns that skip the fix round reach review.** A `DONE_WITH_CONCERNS` concern recorded as not
  correctness/scope is listed in the sc-review brief as an item to verify; each gets a disposition there
  (§sc-review — Triage) and G8 reads them.
- **Heavy items run under the lock.** A **Not verified** item that is a full suite, a build or an E2E run
  goes under overlay `env.heavyLock` (§`${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md`).
- **A report approves nothing.** It is model output, not user approval
  (§`${CLAUDE_PLUGIN_ROOT}/docs/impl-status.md`); `DONE` sets no gate.
- **Telemetry**: append one entry per report to `state.telemetry.implStatus` (shape in the status doc) —
  round, brief, gate, `fresh`/`resumed`, status, reason, concerns, not-verified items (`{item, coveredBy}`),
  the route taken,
  what the next dispatch changed, and the new tier/model when it changed. sc-ship's cost readout prints it;
  it decides no gate.

## Live visual loop (UI natures)
For a nature whose overlay declares `visualCheck` (or that `designer` reviews), the looks are settled here,
with the owner watching the running app — not in review rounds. The rule is
`${CLAUDE_PLUGIN_ROOT}/docs/visual-check.md` (Live visual loop); in short: launch the live app from a
dev/debug build (a release-form build cannot hot reload; build → start emulator → loop on a small host),
record prior device values before changing them and restore those, also on abort; show the change on the
first `visualCheck.profiles` entry, ask in plain words what to look at, and answer vague feedback with 2–3
labelled, uncommitted prototypes on the running app — the chosen one is productionized and the rest deleted.
- **Presentation-only tweaks** (styles, layout, copy, tokens, assets) iterate without re-entering sc-review
  **before the first sc-review only**; any behaviour, state, data or navigation change goes back to sc-tdd
  (Red first). After the first review, every edit goes through the delta re-review and G5–G7 and counts
  against the loop cap.
- **Before G5**, record the prototype cleanup check in `state.visualCheck[<nature>].cleanup` — it is part of
  G5's evidence. Any loop that builds variants (a post-review re-show too) resets `preLoopTree` and
  re-records `cleanup` before its G5.
- Walk the accessibility-floor checks with the owner. Write `state.visualCheck[<nature>]` for every nature in
  `state.nature` (`"n/a"` for a non-UI one). Only the top-level session that talks to the user writes
The narrow async variant exception in visual-check.md step 2 also applies here.
  `owner-confirmed`, in the owner's own words, and only with `state.route.ownerPresent === true`; a subagent
  writes `agent-captured` at most. A route plan may name this loop (§ship-cycle Route plan).

## When a gate goes red
A red G5, G6, G7 or G7b (and a red wave barrier) sends a build-fixer or debugger, and that agent follows
the red-gate protocol in `${CLAUDE_PLUGIN_ROOT}/docs/red-gate.md`: reproduce with the real command first
(command, exit code, tree — "could not reproduce" is `undetermined`, never fixed), read the actual error,
compare against a working example, then one hypothesis with evidence and one minimal change per re-run.
- **The brief carries the record.** Pass the failure's `state.debug` entries into every fix brief for it,
  rejected ones marked "do not retry", require the report's `- Hypotheses:` field and copy its items into
  `state.debug`; a report missing it is re-asked once as a context fetch, never "no report".
- **Counting rides on the fix rounds.** Each fix round is already counted (above); three rejected
  hypotheses on one failure inside a round are reported as `BLOCKED` (design defect) and routed by the
  table — the round's further failure, never a second cap. At loop 2 with two rejected (this failure's
  entries across rounds), prefer sc-design
  over a third guess; at the cap the user decides, with the `state.debug` entries as evidence.
- Repro runs and bisections are heavy: under `env.heavyLock`, with bounded waits
  (§`${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md`). Never rerun until green to pass a gate.

## Verify (this stage owns build + tests, separate from review)
Before a suite or a boot smoke starts a context against a datastore outside this run's own throwaway one, run the
datastore check in §sc-qa — Write targets (#167): starting the app can write.
- **G5**: build succeeds and the **new tests pass** (Green; a deferred nature or `deferred` id list makes it `checklist`, §A test
  report counts only if this run wrote it) — or, where G4 recorded an execution-based
  verification instead, that verification ran and its output was read. Run the nature's build/test commands
  and read the output (§core 2). G5 also needs sc-implement's latest `state.crossArtifact` entry, taken on
  this tree (integrated across stacks), to be `clear` or `n/a: <reason>` — generated table/column comments,
  schema docs, i18n strings and comments that restate a changed decision, checked by someone other than
  the writer (`${CLAUDE_PLUGIN_ROOT}/docs/cross-artifact-check.md`). A fix-cycle change to behaviour a
  design document states puts that document in the grep scope too (#159). A change to a user-confirmed G1 decision or G3 rule
  is a `post-gate-change` pending decision first (§ship-cycle — Asynchronous owner decisions, #150).
- **G6**: no failures **new vs `state.baseline`** (the base-branch reds captured at PREFLIGHT don't
  block — don't make each implementer re-derive "mine or pre-existing?" by stash-and-compare; diff the
  run against `state.baseline.failing`), and core coverage clears its threshold (next bullet). On a
  genuinely new failure, attach a debugger under §When a gate goes red and loop. `baseline.flaky` cases
  are not exempt. Under **`ci-status-only`** every failure blocks unless its suite is in
  `baseline.run.rechecked`. A failure you believe is pre-existing or environment-only is settled by
  rechecking that suite on the base commit — never the working tree — per
  `${CLAUDE_PLUGIN_ROOT}/docs/test-baseline.md`, not by argument. Suites in
  **`state.baseline.unrunnableHere`** — ones this environment cannot start,
  probed and recorded at PREFLIGHT — are diffed **around**: not a regression, and not coverage either
  (§ship-cycle Stage 0.5 — Capture a test baseline). A suite that starts and fails is a failure like any
  other. **There is no path that adds a suite to that set here**: a suite that ran at PREFLIGHT and won't
  run now is a finding, not a quarantine. The one exception is a suite that did not exist at the base
  commit and is gated by the **same dependency whose probe already failed at PREFLIGHT** — it *inherits*
  that entry (`inheritedFrom`), and inheriting is not counting: **G5 does not treat it as Green**, and its
  criterion goes to `review-only (ci-deferred)` (§sc-ship G11).
- **G6 coverage — measured from the report, or recorded as n/a, never skipped.** "Core coverage ≥80%"
  with no named command, report or core set gets skipped silently, which is §core 2 failing quietly. This
  bullet is the whole rule; the field docs are in `${CLAUDE_PLUGIN_ROOT}/docs/ship-cycle.config.schema.json`.
  Per nature in `state.nature`, write one `state.coverage[<nature>]` entry:
  - **Not configured** (no overlay `changeNature[].coverage`): the string `"n/a: no coverage config"`.
    `gates.G6 = pass` with that entry is valid; sc-ship states it in the PR body.
  - **Configured**: record `runStartedAt`, run `command` as its own step, record the report's `reportMtime`,
    then read the file at `reportPath` as `format` — never the command's stdout summary.
  - **Path matched against `corePaths`** = the file's normalised repo-relative path (forward slashes, no
    `./`; a path outside the repo matches nothing). Per format: **JaCoCo** `<package name>/<sourcefile
    name>`; **Cobertura** `<sources><source>` + `<class filename>`; **LCOV** `SF:`; **istanbul** the file
    key. An absolute path drops the repo-root prefix; a relative one takes the first `sourceRoots` entry
    under which that file exists (none configured: the repo root). JaCoCo records no source root, so a
    JaCoCo nature needs `sourceRoots` unless its `corePaths` are written package-relative.
  - **Counted, lines only — branch coverage is not gated**: JaCoCo `<sourcefile>`'s `<counter
    type="LINE">` (`covered` ÷ `covered + missed`); Cobertura `<line hits>`, covered when `hits > 0`, never
    an average of `line-rate`; LCOV `LH` ÷ `LF`; istanbul `coverage-summary.json` `lines.covered` ÷
    `lines.total` (a `coverage-final.json` alone is `format: "other"`). Each file counts once,
    deduplicated by normalised path — a multi-module or per-class listing does not double its lines, and
    natures sharing a `reportPath` run the command once. `format: "other"` must record a `method` (how the
    per-file counts were extracted), or the entry is undetermined.
  - **Base**: PREFLIGHT measures the base commit the same way (command, staleness, matching, counting)
    into `baseline.coverage[<nature>]` — **locally whenever the command can run here, even under a CI
    `baseline.source`**; else from `ciReport`'s artifact for the base commit; else `"unmeasured: <reason>"`.
  - **Result — set by the evidence, not by choice.** `percent ≥ threshold` (default 80) → `pass`, whatever
    the base. Below it: base measured → `floor = min(threshold, base percent)` (a base already under the
    threshold must not get worse); `percent ≥ floor` → `pass`, else `fail`, which loops back like a new
    failure. Base unmeasured → `undetermined (ci-deferred)`, reason `"base unknown"` — never `fail`.
  - **`undetermined`, which blocks**: the command errored before writing a report; the report is missing,
    or `reportMtime ≤ runStartedAt` (left over from an earlier run); it does not parse as `format`; or **no
    entry matches `corePaths`** — zero core lines is a vacuous 100%, not a pass. Paste the error, fix the
    coverage run, re-run (the three-state rule below).
  - **`undetermined (ci-deferred)`**: the command needs a suite in `state.baseline.unrunnableHere`, or the
    base is unknown as above. Not a pass and not a dead end: set `gates.G6 = "checklist"` (as G7b does) and
    sc-ship lists it on the pre-merge manual gate, naming `ciReport` (job + artifact) when configured.
  - Entry shape: `{ result, percent, floor, threshold, report, format, runStartedAt, reportMtime }` (+
    `method` for `other`); an undetermined entry has `percent: null` plus `error` (the run's own error
    text) or `reason` (why it is deferred).
- **No false-green (how you read G5/G6)**: judge pass/fail from the command's **own exit status or its
  machine-readable report** (surefire/JUnit XML, runner JSON) — never from a piped/tailed/grepped stdout
  line. `mvn test | grep -i fail | tail` returns the *pipeline's last* exit code (the tail's `0`), so a red
  build reads green; a `command not found` (toolchain not on `PATH` after sourcing the env) is swallowed
  the same way. Run build/test as their **own** step, check `$?`, then read the report. `set -o pipefail`
  alone does **not** rescue a `grep`-in-the-pipe check — `grep` exits `1` on no match, so a *passing* build
  turns false-RED; drop the pipe, don't just add pipefail. (§core 2.)
- **A test report counts only if this run wrote it and it holds the cycle's tests (G5/G6).** The coverage
  staleness rule above applies to the test-result report (surefire/JUnit XML, runner JSON) too: a report
  left by an earlier round has been read as "all passed" while the real run failed, and a run racing an
  implementer's edits describes neither tree. The **gate owner** (this stage's orchestrator) runs and
  measures every G5/G6 gate run itself, per nature in `state.nature`; an implementer's own run or reported
  exit code is not a gate run, and neither is a CI run (the code stays uncommitted until sc-ship; CI
  results belong to sc-ship's pre-merge re-check). Where the runner can write a machine-readable report,
  the gate reads it; exit status alone is allowed only for a runner that has none (then `report: null`,
  `reportMtime: null`). One run may write both the G5 and the G6 entry.
  1. **No agent writes to that tree while the run is in flight**: start only after every implementer on it
     has reported (Tier L: after the last wave's barrier), and dispatch nobody onto it, not even for the
     next red test, until the run ends.
  2. Delete or rotate the report, then record `runStartedAt` and the tree identity `treeBefore`
     (`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Tree identity). Report and rotation paths must be
     ignored or outside the repo; if they are not, add the ignore first.
  3. Run. Require a report (for a runner that writes one) and `reportMtime > runStartedAt`, where
     `reportMtime` is the oldest report file read. A result restored from a build cache is not a run:
     force the tests to execute.
  4. Require every test id the cycle adds to be in the report and executed (not skipped): every test case
     the cycle's diff adds against the base, minus deleted ones. It is cumulative, not per round, so a
     re-run cannot empty the list and an earlier round's test cannot drop out. An id is the report's own
     (JUnit `classname` + `name`, pytest node id); where the diff cannot be mapped to case ids, use the
     file or class and record the `method`. With no report, the ids come from the runner's own listing
     (e.g. its collect/list mode), recorded as the `method`, or the result is undetermined. Ids in a suite
     in `state.baseline.unrunnableHere` (inherited included) go to `deferred`, not `missing`: a deferred id
     never counts as Green, and its criteria go to `review-only (ci-deferred)` as the G6 bullet above says;
     a non-empty `deferred` list makes the gate `checklist` (below).
     A nature whose suites are all unrunnable here writes `"deferred: <suite>[, <suite>…] unrunnableHere"`, naming every suite, instead of
     an entry and runs no step 2–5, only when every suite of the nature is in
     `state.baseline.unrunnableHere`; otherwise the result is `undetermined`. Its `newTests` are still
     listed from the diff as above, for the manual-gate item. That gate is then `checklist`, never `pass`,
     for G5 and G6 alike.
  5. Take the tree identity again (`treeAfter`) and require it to equal `treeBefore`. A run that itself
     writes non-ignored files changes it every time: that is a finding about the run (ignore its output
     paths), not a code failure.
  If any step fails, the result is `undetermined`, never `pass` (the three-state rule below): paste which
  step failed, fix the run, re-run. That first re-run does not count against `loops[G]`; it withholds a
  result, it is not a failed attempt. An `undetermined` again after the run was fixed is a finding (below)
  and counts. An entry's `result` is that gate's verdict for the nature (G6 diffs against
  `state.baseline`). Record each run in `state.testReports[<gate>][<nature>]`.
  **A G5/G6 `pass` needs every nature's entry `pass`** or `"n/a: <reason>"` (a nature G4 verified by
  execution, with no test run), all with one `treeAfter`; on a pass, `gateTrees[<gate>]` is set to that
  `treeAfter`. **The gate's value comes from its entries in this order:** this order covers the
  test-report part only; a `checklist` needs every other condition of the gate exactly as a `pass` does
  (G5: build succeeds, cross-artifact `clear` or `n/a`). Any `fail` entry, or for G6 a coverage `fail` →
  `fail`; else any `undetermined` entry, or a nature in `state.nature` with no entry → no value is
  recorded, and so do entries on more than one `treeAfter` or, for G6, a blocking coverage `undetermined`
  (fix the run and re-run, as above); else any `"deferred: …"` string entry, any entry with a non-empty
  `deferred` id list, or for G6 a ci-deferred coverage entry makes the gate `checklist`, and only when
  every other nature's entry is `pass` or `n/a` on one `treeAfter` (a deferred nature or id list is one
  pre-merge manual-gate item `from` G5, `closableBy: ci`, §sc-ship G12; ci-deferred coverage keeps its own
  item, §G6 above); else `pass`. A `checklist` sets `gateTrees[<gate>]` to that
  `treeAfter`; with no report entry at all (every nature deferred), `gateTrees[<gate>]` is the tree
  identity taken after every implementer has reported (step 1), equal to the tree the build ran on.
- **No false-red either: a check that errored is not a failing result.** The opposite polarity of the
  above, and the more expensive one, because it sends you to fix code that was already correct. When the
  probe itself fails to run — a stale handle, a driver that died, a helper that raised before reaching the
  thing under test — the honest outcome is **undetermined**, not *failed*. Three states, never two.
  - **The runner already separates them; read that, not the prose** (§core 2): `<failure>` vs `<error>` in
    JUnit/surefire XML, `FAILED` vs `ERROR` in pytest. Where a runner doesn't, the test is the **exception
    type**: the assertion library's own type is a failure; anything raised by setup, a driver or I/O is
    undetermined. "Where it happened" is not usable — a failed assertion is itself a raised exception.
  - **Record the error text with the disposition.** An undetermined check with nothing pasted is
    indistinguishable from a skipped one.
  - **Undetermined never clears a gate — it only withholds a red.** Fix the probe and re-run. A check that
    is still undetermined after the probe is fixed is a **finding**, not a pass, and its criterion cannot
    satisfy G5.
  - Never let the first observation stick: a run reporting "all N failed" with N identical infrastructure
    errors is one broken check, not N broken things.
  - Unlike `baseline.unrunnableHere`, which is pre-committed at PREFLIGHT and resolves ambiguity *toward*
    `failing`, an undetermined check is minted at check time and resolved **by re-running it** — never by
    recording it and moving on.
- **A scripted sweep's exit `0` is an aggregate, not per-file evidence** — re-parse or re-compile the
  files it touched. The trap that makes this more than caution: **parser offsets may be byte offsets, not
  character offsets** (Python's `ast` `col_offset` is UTF-8 bytes; tree-sitter is byte-based; TypeScript
  uses UTF-16 units). Slicing a `str` by them shifts by one position per *extra byte* in every preceding
  multi-byte character, cumulatively along the line — 2 per 3-byte CJK character. The result often still
  parses, so nothing necessarily errors. Slice the encoded bytes, or use the parser's own
  extract-the-source-segment helper instead of doing index arithmetic.
- **G7**: if the change ships an artifact (APK/IPA/binary), run the **real packaging build**. Building is
  not running: a diff touching `releaseSmoke.appliesTo` also needs G9's release-artifact smoke (§sc-qa).
- **G7b — boot/context-load smoke (nature declares `bootCheck`)**: unit tests hand-assemble collaborators
  and sliced ITs skip full wiring, so a framework-wiring defect — a new type caught by an **unchanged**
  bean/mapper/component scan, a bean-scope clash, a missing-property `@Conditional` — passes every other
  gate yet the app won't boot. If the nature declares `bootCheck`, it **has a loadable context** → **run it
  on every non-inert change to that nature's production sources** and require it to pass. This is an
  **outcome floor, not ceremony**: the only thing dialed is whether the nature has a context at all (a
  UI-leaf nature declares none → never boots).
  - **Inert = safe to skip, defined narrowly**: literal code comments / Javadoc (**not** annotations —
    `@Component`/`@Scope`/`@Conditional`/`@MapperScan` edits are wiring changes → always boot), tests, and
    non-runtime assets (images, README, fixtures). **NON-inert by default (always boot)**: production
    resources on the runtime classpath (`src/main/resources/**` — `application.yml`/`.properties`,
    `spring.factories`, `@AutoConfiguration` imports; equivalently a Node DI/container-wiring module, Rails
    `config/`, `Program.cs`, …), build/dependency manifests + lockfiles, and framework config — these are
    prime boot-breakers. **When inertness is uncertain, treat as non-inert and boot** (the outcome bright
    line). "Test-only" = the diff is limited to test paths (`**/*Test.*`, `**/test/**`, `**/*.spec.*`).
  - **Depth — cheap eager context-load**: prefer the cheap full-context load
    (`@SpringBootTest(webEnvironment=NONE)` or equivalent), kept as a **standing test in the suite** so most
    changes pay **zero** extra cost (G5 already runs it). It must force **eager** bean creation — a
    lazy-init context (`spring.main.lazy-initialization=true`) can load green and still fail on first use,
    false-passing the eager `BindingException` this gate exists to catch. It proves the **DI graph is
    constructible**, not the web layer / filters / health endpoint — those stay sc-qa's HTTP bring-up (so
    G7b and G9 are not redundant). A genuinely expensive full-server/health boot belongs in **sc-qa (G9)**,
    not as an always-on G7b floor.
  - **No vacuous green** (§core 2): a `bootCheck` selector that matches **zero** tests exits `0` — treat
    that as **misconfig → FAIL**, not pass. Assert a non-zero context-load test actually ran (read the
    report/count); don't trust exit `0`.
  - **Environment**: `bootCheck` needs a **full-context-capable** env — a **superset** of the sliced ITs'
    needs (an embedded/stubbed datasource sufficient for **every** bean's deps to resolve). The sliced ITs'
    rails are by definition **not enough** — that they were sliced is why the incident slipped.
  - **Can't load a context locally** (no datasource/backing service) → **don't fake a pass**: record a named
    boot-verification checklist item in state and let **sc-ship** surface it in the PR as a pre-merge gate
    (like sc-qa's device-gap deferral). **Never wire an env-dependent boot check into a CI path lacking its
    deps** — it red-blocks unrelated PRs; during an outage, doubly bad (it blocks the fix that restores the
    service). G7b lives in the **cycle** (local/pre-PR), not as a blanket CI requirement.
  - Set `gates.G7b` in state (`pass` / `checklist` / `skip`, with the reason).
- **Lockfile sync**: if you changed a dependency **manifest** (`package.json`, `go.mod`, `Gemfile`,
  `Cargo.toml`, …) that has a **committed lockfile**, regenerate the lockfile in the same change. CI and
  release builds install from the **lockfile** (`npm ci`, `--frozen-lockfile`, …), so a manifest-only edit
  is inert — or reinstalls the old version and re-breaks the very build you fixed. (`npm install
  --package-lock-only` regenerates the lockfile without touching `node_modules`.) In a workspace, keep the
  single root lockfile; delete stray per-package ones.
- Do **not** commit or open a PR here — that's `sc-ship`, after review.
- **Check `state.gitFreeze.active` before any git write — and, when `releaseOn` is `job-complete`, before
  editing tracked files at all.** G8 can loop back here while an **out-of-process reviewer is still reading
  this working tree**, and one badly-timed write hangs it indefinitely (§sc-review — Git-write freeze).
  Under `releaseOn: "snapshot"` the tree is yours and only branch moves are barred; under
  `releaseOn: "job-complete"` the reviewer is on the live tree, so the edits themselves must wait. The
  better move is usually neither: if the fix will rewrite what the reviewer is reading, that job is
  **superseded** — cancel it, release the freeze, and re-launch against the fixed head (§sc-review).
- Record `gates.G5/G6/G7/G7b = <each gate's own result>` in state, each with `state.gateTrees[G]` = the
  tree identity it ran on (§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Tree identity),
  `state.testReports` with G5 and G6 (§A test report counts only if this run wrote it), and
  `state.coverage` with G6.

## Model routing
executor + build-fixer run at the **mid** tier. Cheap path first: implement on mid → verify → escalate
only the failing fix (or a risk-zone diff) to a higher tier.

**Pass `model = state.models['implement']` and `effort = state.effort['implement']` on the
executor/build-fixer calls** (both resolved at PREFLIGHT) — never the agent type's defaults (§core 6).
An escalated fix passes the higher tier explicitly too.

**Telemetry**: when you set `gates.G5`…`G7b` in state, append this stage's row to
`state.telemetry.stages['implement']` — the resolved tier, model and effort, plus whatever usage the host
actually exposed (tokens/cost/wall-clock) and `null` for what it didn't. **Never estimate a figure.** The
run's cost readout is assembled from these rows at G13 (§`${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md` — Cost readout); a stage that writes no
row is simply absent from it, so the readout under-reports rather than lying.
