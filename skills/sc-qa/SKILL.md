---
name: sc-qa
description: Stage 6 of ship-cycle. Independent, adversarial QA of the running system — integration/E2E/exploration/regression, with special focus on seams (front↔back contract) when implementation was split across stacks. Conditional; skip for trivial changes.
---

# sc-qa — integration & seam QA (Stage 6)

When implementation is **split by stack**, nobody owned end-to-end — so a separate agent brings the
system up and checks it **independently and adversarially**, distinct from the unit tests the
implementers wrote.

## Write targets and environment restore
Before any data-changing step — create/edit/delete, a settings write or an install — run the precheck.
Read the active account, device and backend from command output and compare each with `match`.
Overlay `qa.writeTargets` names each target's `name`, `kind`, `match` and `writable`.
Absent overlay targets → use targets the user names at G1, recorded in `state.qaTargets` (`by:"user"`).
None named → every target is not writable (fail-closed).
Permit the step only if every affected target is identified and matches a `writable: true` entry.
Any matching `writable: false` entry denies the step; denial wins.
**Schema scripts and app start are data-changing steps too (#167).** DDL, seed and migration scripts, and starting
the app or a test context against a datastore outside this run's own throwaway one, need the same precheck.
Before the first start or connection, resolve the effective datastore from the active profile, environment and
overrides (print host and database name, never credentials). Starting against a target that is not
`writable: true` is allowed only when the effective config shows that nothing writes on start: automatic schema
and batch initialisation off (`ddl-auto`, Flyway/Liquibase on start, `sql.init`, batch schema init, or the stack's
own switch), **and** schedulers, queue consumers and startup jobs off. That is the one exception to the
writable-target rule above, and it covers the start alone, not the steps after it; not confirmed → `write-blocked`.
The same check applies wherever a stage starts a context: the PREFLIGHT baseline, G5/G6 suites and G7b.
A script that "would fail anyway because the tables exist" is still a write.
**Every QA subagent brief repeats the non-writable targets by name** and says that DDL and app start count;
"read-only" alone is not a brief. Recommend read-only credentials for them where the project has some.
Entries matching the same target with conflicting `writable` values → park and ask.
Name that flow `write-blocked`; degrade it to contract/review-only.
Carry it to sc-ship's claim map as **review-only** and put the unverified flow on the pre-merge manual gate.
Target not listed or not identifiable → park and ask; never improvise a target.
If write-blocked flows are the only coverage of a criterion, G9 is `degrade`.
Before changing anything, record `state.qaEnv`: emulator (AVD/image running), build (package +
version/hash installed), and settings (each key's value read before change).
Restore on success and on abort, then read back every value.
A differing read-back sets `restored:"mismatch: <key>"`, never `restored:true`.
Report the mismatch to the user and add a pre-merge manual-gate item; only equal read-backs allow true.
Overlay `qa.restore` may supply environment restore commands; `visualCheck.restore` stays the command list.
A write-block or a restore is not a failure: no `loops` increment.
The existing reachability-blocked QA rule (#21) stays as is.

## Do
- Save QA logs in `state.artifactDir`; in an epic, deliberately deferred observations become carries.
- **Bring the system up** and exercise the **core user flows** for real (actual API calls / E2E driver),
  not mocked.
- **Seam checks**: verify the front↔back **contract** — field names, types, status codes, error shapes,
  pagination, auth headers. Contract mismatches between separately-built stacks are the #1 seam defect.
- **Exploration + regression**: probe edge cases and adjacent flows the change could have broken —
  including the **N≥2 / batch case**: a defect that only surfaces with multiple rows/items (ordering,
  dedup/merge, pagination, generated-key linking) is invisible when you exercise just one.
- **Written ≠ run — integration/seam tests must EXECUTE against the real dependency (or an equivalent) and
  pass.** A test that only **compiles** is not coverage: a DB integration test can compile green and fail on
  first real execution — a sequence/identity key `useGeneratedKeys` never populated (so the test binds
  `null`), a NOT-NULL column left unseeded, a migration not applied. `@Disabled`, a suite skipped because
  DDL/seed/auth wasn't provisioned, or "it builds" all read as *done* while covering nothing — the same
  false-green class as a masked exit code (§core 2). Require the actual **run log** (executed count > 0,
  all green) as evidence; a **zero-executed or skipped** suite is a FAIL/deferral, not a pass. If the env
  genuinely can't run them, take the honest degrade below (contract-level + log the deferral) — never bank a
  compiled-but-unrun suite as verified.
- **Env-gated skips are a `degrade`, never a pass (#152).** An integration class that skips itself on an
  environment gate (an owner-only flag, a missing credential or database variable) did not test the change;
  its result is undetermined, which G9 records as `degrade`. Count the skipped tests per class: run them
  before merge (ask the owner to provide the environment) or list them as a pre-merge manual-gate item with
  the reason. A suite passing "with notes" that skipped 88 tests is `degrade`, not `pass`.
- **ITs mirror production (#152).** An integration test uses the production repository/mapper code, with the
  same statement order and transaction boundaries, not hand-copied SQL or a reordered "write, then lock".
  A test that does the setup differently from production can mask a defect production hits. Check this on
  every IT the change adds or relies on.
- **The one carve-out, and where it stops: `baseline.unrunnableHere`** (§ship-cycle Stage 0.5 — Capture a
  test baseline). A suite the environment **cannot start** — no DB reachable, a service absent, a sandbox
  policy refusing the connection, each recorded at PREFLIGHT with a **probe** — is neither a pass nor a
  regression: G9 diffs around it. That is the whole of the exception. A suite that **starts and skips
  itself** (`@Disabled`, zero-executed, DDL/seed/auth not provisioned) is **still a FAIL/deferral**;
  moving it into `unrunnableHere` mid-cycle to get past this gate is the precise abuse this category must
  not enable, and the pre-committed set plus the probe requirement is what forbids it. And quarantine is
  not coverage: a criterion whose only evidence is an unrunnable-here suite ships as
  **`review-only (ci-deferred)`** (§sc-ship G11) on the pre-merge manual gate (§sc-ship G12), never as
  `test`. And quarantining changes the **label, not the work**: 0.2.23's honest degrade still applies in
  full — contract-level seam verification for every criterion the quarantined suite was meant to cover,
  plus the logged deferral. `unrunnableHere` is where you record *why* a suite didn't run; it is never
  permission to skip the fallback that stands in for it.
- Headless is fully feasible for backend (boot + curl) and web (dev server + an E2E driver); native
  mobile is partial (device/emulator screenshot → a vision agent, or a UI-automation CLI).
- **Never match a process by a pattern that can match the matcher.** `pkill -f "python app.py"` **can**
  match the shell or tool wrapper that launched it — whenever their own command line contains the pattern
  (`bash -c "python app.py"`) — so the kill lands on the agent's session and surfaces as an unrelated exit
  code. `ps | grep foo | xargs kill` matches the `grep` as well, which makes a wait-loop built on it never
  terminate: it is always waiting on itself. **Stop the server the way it was started** — its own stop
  command, the container, the job — which is both the portable answer and the correct one. When you must
  match, anchor the pattern so it cannot match a command line that merely contains it (`pgrep -x`, a
  `^...$` regex), or identify the process by its executable (`readlink /proc/<pid>/exe` on Linux).
- **E2E prerequisites**: a live backend + an **authenticated session + seeded data** are needed to
  exercise real flows. If the environment can't provide them (no local backend, no seed/auth), **don't
  fake a pass** — degrade G9 to **contract-level seam verification** (assert the front↔back DTO shapes
  match by reading both sides) and **log the deferral**. Contract verification catches the most common
  multi-stack defect (field/type drift) even without a running system.
- **Reachability precheck — "the record exists but *this* user can't get to it" is a first-class outcome,
  not a skip.** A live backend + auth is not enough: an owner/writer/role-gated feature needs the test user
  to actually own or be permitted to reach the target record, or the detail endpoint returns empty/not-found
  and the affordance never renders — so the flow **cannot be driven live** no matter how healthy the stack
  is. Before driving a flow, check the precondition (can this user reach the record/affordance the change
  touches?). If not: **name it "reachability-blocked"**, degrade that criterion to contract/review-only
  verification, and record *why* (which ownership/role/flag gate blocked it) — carried into sc-ship's claim
  map as a **review-only** label. Do this **once, mechanically**, instead of improvising a "review-verified"
  note by hand every cycle. The blocked state is honest and expected for owner-gated features; hiding it as
  a clean pass is the failure.
- **Device-only UI, no emulator**: when a change's real behavior is visual/native (timer tick, chart/ring
  render, gesture, navigation) with **no front↔back seam**, and no device/emulator is available, automated
  QA = **full-suite regression + integration checks** (real i18n/store/data resolution — not mocks) +
  **typecheck/bundle**. Then **emit a concrete on-device manual checklist** — one observable behavior per fix —
  into the PR and mark it a **pre-merge manual gate**. The checklist IS the honest deferral: don't fake a
  visual pass, and don't silently skip.

## Cut per-cycle spin-up cost (opportunistic, overlay-gated)
In a continuous run, a fresh worktree → dep install → server boot → e2e install *every cycle* dominates
wall-clock. When overlay `env` opts in, reuse instead of re-spinning — but never at the cost of a real
check:
- **Reuse a running dev server** (`env.reuseDevServer` — a bare port, `{port, healthPath}`, or `true` to
  auto-detect): if a server is already healthy, drive QA against it instead of booting a fresh one. Boot
  clean only when the change needs isolation (schema/migration, a server-config or dependency change) or
  the health check fails.
- **Share the dep store across worktrees** (`env.sharedNodeModules`): a pnpm store or a linked
  `node_modules` so each per-stack worktree doesn't re-download the full tree (see PREFLIGHT). This is the
  one knob here that is **destructive on teardown**: a linked `node_modules` is a path by which a
  recursive delete of a worktree reaches into the shared store and wipes it for every other consumer. (A
  pnpm content-addressable store shares by *hardlink* and is not exposed to this — but you rarely know
  from the cycle which form the project used, so the rule applies either way.) Turning this on means
  **stopping to read sc-ship's Cleanup (G13) step 1 and running its link sweep before any worktree is
  deleted** — the rule without its commands is not a procedure.
- **Reuse one e2e install** (`env.reuseE2EInstall`): Playwright browser binaries are cached — reuse a
  single e2e package install rather than `npm ci`-ing it per worktree.

These are **speed knobs, not correctness ones**: if a reused server or its residual state could mask the
change under test, boot clean and say so. Absent the `env` section, always spin up fresh.

## Mobile visual QA — emulator/simulator screenshot loop
A release build and a full suite are heavy: run them under overlay `env.heavyLock`; an emulator is
long-lived, so check headroom and launch it detached, never building while it runs on a tight host
(`${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md`). A lock-wait timeout leaves the QA step **not run**, reported.
Native UI changes **can** be verified automatically when an emulator/simulator is available: drive the
app, capture the screen, and let a vision agent read it — a real "agent sees the UI and iterates" loop,
not just a manual checklist. Two setup traps eat hours if unanticipated — surface them in PREFLIGHT for a
mobile nature:
- **Local dev-client build toolchain pin.** A managed-workflow prebuild can emit a build tool (e.g.
  Gradle) **too new** for the framework's own plugins, which reference an API the newer tool removed → the
  build fails before any screen renders. Pin the build tool to the version the framework supports.
- **Bundler ↔ device networking.** When the dev env and the emulator live in different network namespaces
  (e.g. a Linux dev env + a host-run emulator), the standard `adb reverse`/localhost path can point the
  device at the wrong host and the client gets an empty-stream error. Bind the bundler to all interfaces
  and point the dev client at the dev env's reachable IP directly.
- **Capture**: `adb exec-out screencap -p > shot.png` (binary-safe) → the vision agent reads the PNG.
  Loop: change → reload → capture → read → assess.
- **Human login (#153).** If a flow needs the owner to log in, check that precondition before taking the heavy
  lock and never hold the lock while waiting (state `waiting-owner` if it must be held). Tell the owner in one
  line: tab-title marker, port, URL (§`${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md` — Human preconditions). The
  wait has a timeout; on expiry release the lock, record G9 as `degrade` (the checks are undetermined, on the pre-merge manual gate) and notify the coordinator.
- **Auth-gated screens**: get past the gate with the real backend's signup/login to obtain a token — a
  shell can't inject a token into the device's encrypted store. Snapshot the authed state to reuse.
- **Cheaper tier — component isolation (CDD).** Booting the whole app per iteration is the expensive path.
  For component/layout/token regressions, render components **in isolation** (e.g. a Storybook via
  react-native-web) and screenshot them in a **headless browser** — no native build, no emulator, far
  cheaper per shot. Two caveats: (1) it **complements, not replaces** the emulator pass — react-native-web
  drops native-only modules and isn't pixel-identical to native, so whole-app/native visual QA stays an
  occasional top tier; (2) the real token sink is **loop discipline**, not the harness — use the vision loop
  to verify *"does it render / did we break it"*, **not** to iterate subjective aesthetics ("nudge left,
  darker", which doesn't converge and burns tokens). Pin aesthetics in design tokens + acceptance criteria
  up front, where they settle cheaply.
- Still not verifiable this way: camera/scanner, platform health APIs, push, native share/file pickers →
  those go on the on-device manual checklist below. Fall back to that checklist entirely only when **no**
  emulator/simulator can be stood up.

## When to run / skip
- **Run** for real features and any change that crosses a seam.
- **Skip only as decided.** With a route, only the route decides: skip when
  `state.route.stages['sc-qa']` = `skip: <reason>` and there is no basis rise against `state.route.basis`
  (larger `state.size`, or a `state.risk` tag or `state.nature` not in it — a rise re-shows the skip first,
  §ship-cycle Route plan). With no route, skip only when `state.size` is `S`. Log the skip reason —
  except the release smoke, which a touched `appliesTo` still requires (§Release-artifact smoke). When it
  runs, run the route's QA form (`state.route.qa`; absent, the full set). A stage does not re-judge
  triviality for itself: PREFLIGHT owns the tier, the user confirmed the route at G1, and both only grow
  (§ship-cycle Stage 0.2, Route plan), so a run that recorded `M`/`L` with no route skip cannot skip QA by
  deciding on its own that it looks isolated.

## Boot smoke (G7b) vs. this stage's bring-up
G7b already ran the eager context-load back in Green (sc-implement). When this stage does a **full
bring-up** (a real boot), that bring-up **re-covers** the same context — so don't add a *third* boot
solely to re-satisfy G7b; note in state that G9's bring-up covered it. G7b stays owned by Green and fires
**even when QA is skipped** (a non-seam framework-wiring change), so a skipped QA never means boot went
unchecked. G9's HTTP bring-up also covers what a `webEnvironment=NONE` context-load can't (web layer,
filters, health endpoint).

## Release-artifact smoke (overlay `changeNature[].releaseSmoke`)
G7 proves the shipped artifact **builds**; the flows above usually run on a dev/debug build. Some defects
exist **only in the release form** — code shrinking/optimisation (keep rules), release signing, production
config — so they pass every other gate. Real case: a third-party SDK login crashed only in the release
build, because the shrinker stripped a generic type signature the SDK's HTTP layer read reflectively;
dev-build E2E was green. This section is the one source of truth for the rule; other files point here.
- **Trigger.** A nature declaring `releaseSmoke` is checked against the **whole diff**: if any changed path
  matches one of its `appliesTo` globs (repo-relative — they may lie outside the nature's own `match`, e.g.
  a root lockfile), the smoke is **required** this cycle. Typical globs: build config, shrinker/proguard
  rules, native modules, signing config, dependency manifest and lockfile bumps.
- **What it is.** Build with `releaseSmoke.artifact` — the release form exactly as shipped: shrinking on,
  release signing, production config — install/run it (on `releaseSmoke.device` when named) and exercise
  **every** flow in `releaseSmoke.flows`. A dev, debug or "release but unshrunk" build **does not count**.
- **Evidence.** Per flow, its own evidence (log excerpt, screenshot path, E2E run log). Once per entry:
  - **the artifact** — path, checksum, build variant — and `tree`, the tree identity it was built from,
    which **must equal `gateTrees.G9`** (an artifact from another tree proves nothing about this one);
  - **the installed package is that artifact** — the installed path plus its checksum, or the version code
    the artifact carries — so a stale or dev install already on the device cannot stand in for it;
  - **release-form indicators** — the installed package is not debuggable, and the shrinker's mapping
    file exists for this build.
  A flow with no evidence was not exercised; one failing flow makes G9 `fail`.
- **Deferral is admitted, not chosen.** Before any part is deferred, the release-form artifact **must have
  been built** (a build that fails is a G9 `fail`, not a deferral) and a device/emulator start **attempted**
  — record both logs. Then defer only what could not run:
  - **No release signing key**: build the shrunk/optimised release form with substitute (e.g. debug)
    signing and run the flows on it — that **is** valid evidence for every flow that does not depend on
    the signature. Only the signing-specific part (signature-bound login, store verification, the signed
    install itself) is deferred, in the entry's `deferred` list with its reason.
  - **No device or emulator could start**: the whole entry is `result: "deferred"`, with its reason and
    the two logs.
  Any deferral sets G9 to `degrade` (when nothing else failed) and goes on the pre-merge manual gate
  (§sc-ship G12), one item per deferred flow or part — the same path as a G7b `checklist` or a ci-deferred
  G6. **A deferral never counts as a pass**, and a dev-build run is not a partial one.
- **Not triggered** → `releaseSmoke[<nature>] = "n/a"`. A nature without `releaseSmoke` →
  `"n/a: no releaseSmoke config"`; if that nature's G7 builds a shipped artifact, say so in one line each
  cycle, so an undeclared smoke is visible rather than silently absent.
- **Neither the size tier nor the route skips it.** A Tier S change can be a one-line keep rule. When QA
  is otherwise skipped (Tier S or a route skip) and `appliesTo` is touched, this stage runs the release
  smoke and only that: `gates.G9` is the smoke's outcome (`pass` / `degrade` / `fail`), and the rest of QA
  is recorded beside it as `n/a: Tier S — <reason>` or `n/a: route — <reason>`, carried to the PR body.
  Skipped with nothing touched: `gates.G9 = "n/a: Tier S — <reason>"` or `"n/a: route — <reason>"`. That
  `n/a` depends on the diff, so record `gateTrees.G9` with it too — a later commit that
  touches `appliesTo` must clear it on resume.
- **Staleness.** When the resume reconcile clears G9 (tree mismatch), it clears every `releaseSmoke` entry
  with it: a smoke run on another tree is evidence for that tree only.

The entry lives in `state.releaseSmoke`, one per nature (shape: `${CLAUDE_PLUGIN_ROOT}/docs/state-file.md`).

## A diff or golden run leaves no failure artefacts
When a screenshot-diff harness (`visualCheck.diff`) or a golden suite runs, its output dir is cleared before
the run; not cleared before the run → `undetermined`, never clean. After the run, any file in that output
matching the default failure-artefact globs (`**/failures/**`, `**/__diff_output__/**`) makes it a failed
diff: a G9 defect — or, when the golden update is part of the change, the updated golden is committed and
the artefacts are not. No evidence index, QA summary or G11 row says clean or pass while such a file exists.

## Flag-OFF comparison

Every PR touching a flagged nature runs an `offEqualsBase` step, including Tier S and routed QA skips.
Compare the flag-OFF build or render against the base commit using a screenshot or render diff.
Write `state.offEqualsBase[<flag>]: { result, evidence, baseSha, tree }`; `tree` equals `gateTrees.G9`.
Identical is part of G9 `pass`; a difference makes G9 `fail`.
Cannot run makes G9 `degrade` with a pre-merge manual-gate item, unless any check failed: `fail` wins.
Every flagged comparison must be identical for pass; record all evidence in
`state.offEqualsBase[<flag>].evidence`.
Clearing G9 clears this result; a stale `tree` is never reused.

## Gate G9 (to advance to `sc-ship`)
- Core flows reproduced; **0 new defects** (new vs `state.baseline`, ignoring `baseline.unrunnableHere`;
  `baseline.flaky` is not exempt; under `ci-status-only` every defect blocks unless its suite is in
  `baseline.run.rechecked` — `${CLAUDE_PLUGIN_ROOT}/docs/test-baseline.md`);
  front↔back contracts hold; **every integration/seam suite that *can* run here actually ran (executed
  count > 0) and passed — a compiled-but-unrun or `@Disabled` suite does not satisfy G9** (degrade honestly
  if the env can't run them, don't bank it as passed). A suite in `unrunnableHere` doesn't block this gate
  and doesn't satisfy it either; **if that set is the *only* coverage for the change, G9 is a `degrade`,
  not a `pass`.**
- **Release smoke** (§Release-artifact smoke): every nature's `state.releaseSmoke` entry is a `pass` whose
  `tree` equals `gateTrees.G9`, an `n/a`, or carries a deferral (→ G9 `degrade`).
- **UI natures**: the owner's confirmation in `state.visualCheck`
  (`${CLAUDE_PLUGIN_ROOT}/docs/visual-check.md` — Visual evidence) covers the appearance of the screens it
  names, not their behaviour; QA does not repeat the live loop, and still owns the flows, seams and
  release smoke. An edit made during G9 goes through sc-review's delta re-review and G5–G7.
- Set `gates.G9 = pass|degrade|fail` in state (with `state.gateTrees.G9` = the tree identity QA ran on, §`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Tree identity) as **`pass` / `degrade` / `fail`, with the reason** — the same three-way shape
  `gates.G7b` already uses (`pass`/`checklist`/`skip`). A `degrade` is **not** a failure: do **not** loop to
  `sc-implement` with a debugger that cannot conjure a database, and do **not** write `pass` because the
  gate had no other value to take. Carry its reason to the pre-merge manual gate, where G12 honors it
  (§sc-ship G12). A gate with no truthful value is how false-green gets written by an honest agent. On a
  genuine `fail`, loop to `sc-implement` with a debugger attached (§When a gate goes red).

## When a gate goes red
A genuine G9 `fail` is fixed under the red-gate protocol (`${CLAUDE_PLUGIN_ROOT}/docs/red-gate.md`), run
by the debugger sc-implement dispatches. QA's part is the reproduction: hand over the failing flow or
suite with its real command, exit code and tree, the actual error and the evidence path — not a summary.
That hand-off is the protocol's reproduce step; the fixer re-runs it once to confirm. A flow that failed
once and not on a rerun is `undetermined`, not passed: it leaves by the doc's three exits (classify and
fix, base-commit recheck, or park and ask), and never rerun until green. Each tested hypothesis lands in
`state.debug`, so a later G9 round does not retry a disproved cause; the rounds count toward `loops[G9]`
as the doc's counting says, and three rejected inside a round route as `BLOCKED`
(design defect).

## Model routing
qa-tester + verifier run at the **mid** tier.

**Pass `model = state.models['qa']` and `effort = state.effort['qa']` on the qa-tester/verifier calls**
(both resolved at PREFLIGHT) — never the agent type's defaults (§core 6).

**Telemetry**: when you set `gates.G9` in state, append this stage's row to
`state.telemetry.stages['qa']` — the resolved tier, model and effort, plus whatever usage the host
actually exposed (tokens/cost/wall-clock) and `null` for what it didn't. **Never estimate a figure.** The
run's cost readout is assembled from these rows at G13 (§`${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md` — Cost readout); a stage that writes no
row is simply absent from it, so the readout under-reports rather than lying.
