---
name: sc-tdd
description: Stage 3 of ship-cycle. Turn acceptance criteria into failing tests before implementing (TDD Red). Runs the tests and confirms they fail for the right reason. Test type is chosen by change nature from the project overlay. The default for logic changes; layout/copy/config verify by execution instead.
---

# sc-tdd — write failing tests (Stage 3, Red)

**Test-first for logic (§core 3).** For anything with a contract — a function, an endpoint, a state
machine — the failing test comes before the production code, because it is the cheapest way to find out the
contract is wrong. This stage produces those tests; the next makes them pass.

**When this stage is the wrong tool**, say so in one line and move on: a layout fix, a copy change, a config
bump or most UI tweaks are verified by running the thing, and a red-then-green unit test around them proves
little. Name the execution-based verification instead — it is what G4 accepts in place of Red evidence. When
it is genuinely unclear which case you are in, write the test: it costs little and settles it.

**Route first.** On a design-only route (`state.route.kind = "design-only"`) this stage is not entered — the
orchestrator records G4 `n/a: route — design-only route` and goes to sc-ship
(`${CLAUDE_PLUGIN_ROOT}/docs/design-only-route.md`). Otherwise, when `state.route.stages['sc-tdd']` is `skip: <reason>`, check two things before honouring it
(§ship-cycle — Route plan): no basis rise against `state.route.basis` (larger `state.size`, or a `state.risk`
tag or `state.nature` not in it), and the change really is layout, copy or config. If it has a contract after
all — a function, an endpoint, a state machine — grow the entry to `run` (a `route` log row, the user told)
and write the tests. Otherwise run the verification the reason names and record `gates.G4 = "n/a: route —
<reason>"`. The skip path still pins any `state.reviewFocus` entries (`n/a` only for a layout, copy or
config item); a logic entry grows this stage to `run`. When the route says `run`, this stage writes failing
tests: the G4 execution alternative below is for cycles with no route, where this stage still judges for
itself.

## Do
1. For each acceptance criterion, write a test that encodes it: **Given/When/Then**, descriptive name.
2. Choose the test type by **change nature** (from the overlay `changeNature[].tests` for this diff) —
   e.g. unit (service/domain) + integration (controller+DB) for backend; component/E2E for web;
   unit + algorithm for mobile. Don't write test types the nature doesn't call for.
3. **Run them and read the output.** Confirm they **fail for the intended reason** (missing behavior),
   not a compile error or typo. A test that passes now, or errors for the wrong reason, is not Red — and a
   **connection-refused init error is the wrong reason**, not Red evidence. When a new suite is gated by a
   dependency already quarantined at PREFLIGHT, it **inherits** that entry (§ship-cycle Stage 0.5 — Capture
   a test baseline) rather than counting as Red: it is Red-deferred, its criterion carried to
   `review-only (ci-deferred)`, and it is not counted as Green at G5 either.

## Pin the review focus
Each `state.reviewFocus` entry (§`${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md`) is pinned like a criterion:
a test that drives its `input` and asserts its `expected`, run and seen failing for the right reason, recorded
as `pinnedBy: "<test id>"`. `pinnedBy: "n/a: <reason>"` — naming the execution-based verification that
covers it — is only for a layout, copy or config item (§core 3); a logic entry always needs a failing-first
test. An entry whose test passes before the change is not pinned: correct the entry (same `id`, `pinnedBy`
the existing test, listed in the G4 report — the list is append- or annotate-only after G3) or fix the test.
When sc-design did not run (a route skip or Tier S) and the list is absent, write at most two entries
yourself, `source: "sc-tdd"`, and list them in the G4 report — or record `[]` when you checked and found
none; when this stage is route-skipped too, the field stays absent.

## Cover the plural case (N≥2), not just the singular
A test that exercises **one** item passes while a bug that only manifests with **two or more** hides:
off-by-one/index bugs, ordering & sort assumptions, batch operations, dedup/merge, pagination, and (a
real example) a **multi-row insert whose DB driver returns only one generated key** — so an in-memory
"keys → child rows" link silently cross-wires once there are ≥2 rows. If the change touches a collection,
a batch write, id/key assignment, ordering, or any "for each" path, **write the N≥2 case and assert the
cross-item relationship** (row A links to A, row B to B — not "some row got linked"). The single-item test
is a false-confidence trap; the plural case is where the design's correctness actually lives.

## When the stack has no UI/component test harness
Some stacks can't unit-test rendered output (e.g. React Native without a component-testing lib, or any UI
with no render harness). Don't skip Red, and don't bolt on a heavy harness just to satisfy it: **extract the
change's pure logic** — formatters, calculators, selectors/reducers, time/geometry math, i18n resolution —
into testable modules and write the failing tests there. The thin UI wiring that remains (props, layout,
event handlers) is covered by `sc-review` (designer lens) + the `sc-qa` on-device checklist, not by faked
component tests. If a fix genuinely has **no** extractable logic, say so explicitly and route its
verification to review/QA rather than writing a vacuous test.

## Don't
- Don't implement the feature to make them pass — that's `sc-implement`.
- Don't write vacuous tests (asserting trivialities) to fake Red.
- **Pin the harness.** A new or changed golden, snapshot or screenshot test pins the clock (fixed
  `currentDate` or fake timers), the time zone and the locale: output that follows the wall clock, time zone
  or locale is a test defect, and G4 does not pass on it.

## Integration tests mirror production (#152)
An integration test uses the production repository/mapper code, with the same statement order and
transaction boundaries (lock before write, one transaction where production uses one). Hand-copied SQL or a
reordered setup can pass while production fails. Its fixture does what its test name claims. A test class
that skips itself on an environment gate is not Red evidence and not G9 evidence (§sc-qa).

## Gate G4 (to advance to `sc-implement`)
- Failing tests exist for the **core logic** of every acceptance criterion, and you have **run them and
  seen them fail** for the right reason. Set `gates.G4 = pass`.
- **Or** the G4 state `red-skipped: <reason>` (#157) when the tests were written first but the failing run
  was not executed. First try the single new test class (cheaper than the full suite, stronger than a
  compile failure); `red-skipped` needs evidence that this too is infeasible (for example each build over 10
  minutes even for one class). Then `gates.G4 = pass` with the gate-log evidence `red-skipped: <reason>`
  (§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Gate log), like `post-hoc`. It is never a silent `pass`: the
  G11 claim map shows `Red: skipped - <reason>` for the claims those tests cover and the PR body carries it.
- **Or** (no route, or a route skip — see Route first), for a layout/copy/config change where test-first
  is the wrong tool (§core 3): the
  execution-based verification is named, was run, and its output read. Record it as
  `gates.G4 = "n/a: <the verification you ran>"` — a named alternative, never a silent skip.
- Either way, every non-superseded `state.reviewFocus` entry has its `pinnedBy` — a failing-first test, or
  a named `n/a: <reason>` for a layout, copy or config item only. G4 does not pass with an entry unpinned.

## Model routing
test-engineer runs at the **mid** tier.

**Pass `model = state.models['tdd']` and `effort = state.effort['tdd']` on the test-engineer call** (both
resolved at PREFLIGHT) — never the agent type's defaults (§core 6).

**Record the gate** with `${CLAUDE_PLUGIN_ROOT}/scripts/cycle-state.cjs` (state and log row in one call).
**Telemetry**: when you set `gates.G4` in state, append this stage's row to
`state.telemetry.stages['tdd']` — the resolved tier, model and effort, plus whatever usage the host
actually exposed (tokens/cost/wall-clock) and `null` for what it didn't. **Never estimate a figure.** The
run's cost readout is assembled from these rows at G13 (§`${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md` — Cost readout); a stage that writes no
row is simply absent from it, so the readout under-reports rather than lying.
