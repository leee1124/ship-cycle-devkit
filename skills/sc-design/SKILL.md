---
name: sc-design
description: Stage 2 of ship-cycle. Design + adversarial design review. An architect produces interfaces/boundaries/tradeoffs (READ-ONLY, no code); a critic attacks the failure modes until zero unresolved objections remain. Enforces layered architecture and DDD from the engineering constitution.
---

# sc-design — design + review (Stage 2)

Two roles, run as separate agents for real adversarial separation.

**Route first.** When `state.route.stages['sc-design']` is `skip: <reason>` and there is no basis rise against
`state.route.basis` (larger `state.size`, or a `state.risk` tag or `state.nature` not in it), record
`gates.G2/G3 = "n/a: route — <reason>"` with its log row and hand over to the next stage the route runs — the
skip was confirmed at G1, so this stage does not re-judge it. A rise re-shows the skip first; a loop-back here
grows this stage to `run` (§ship-cycle — Route plan). Skipped, the review focus is sc-tdd's to write
(`${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md` — Tier S and route skips).

**Design-only route.** Under `state.route.kind = "design-only"` this stage is the cycle's work
(`${CLAUDE_PLUGIN_ROOT}/docs/design-only-route.md`). With `state.route.designMode = "critic-only"` there is no
architect: the critic attacks the existing design named in the criteria, and each objection ends with the
owner's disposition in their words (`accepted`, `rejected: <reason>`, or `resolved` after a fix the critic
ruled holds); G2 means the existing design's interfaces are stated in the doc, G3 means no objection is left
without a disposition. When G3 passes the stage hands over straight to sc-ship. A code cycle handed off from one (`state.handoff`) reads the
carried design as round 1's input.

## Design (architect — READ-ONLY, no code)
Produce a design doc, not an implementation:
- **Interfaces & boundaries**: the contracts (APIs/DTOs/module seams) the change introduces or touches.
- **Verify contracts, never assume them** (hard rule): for any API/DTO/entity the change integrates with,
  read the **actual** endpoint/entity/serialized response and record the real field names/types — do not
  guess from a plausible-looking shape. Assumed contracts silently propagate to the implementer and
  surface as runtime crashes (a real dogfood run passed `{exerciseName,weight}` when the endpoint
  returned a JPA entity `{exerciseId,estimated1rm}` → the widget crashed). If the backend returns a raw
  entity, flag it (constitution #6) and design the frontend against the *actual* serialization.
  This is the per-feature guard; for a **first cross-surface integration or a large/ahead-of-backend
  surface**, run the macro sweep (`sc-audit`) first — a whole surface can drift on assumed contracts and
  stay green until the first real integration.
- **Entry paths** (when the trigger in *Entry-path inventory* below applies): the inventory of every way
  into the touched screens, each with a criterion. Every architect whose slice moves an entry owns its part.
- **Claim evidence**: each load-bearing claim about existing code or dependencies (a library internal, code
  outside the change, an external API contract, a persisted data shape) carries its evidence — `path:line`,
  dependency source, doc URL or command output.
  Rule and definitions: `${CLAUDE_PLUGIN_ROOT}/docs/claim-evidence.md`.
- **Review focus**: `state.reviewFocus[]` — at most five inputs or failure modes the criteria or the design
  imply but no existing test exercises, ranked by likelihood × harm: `{id, input, impliedBy, uncovered
  (cited), expected}`. Per feature and concrete, never a generic edge class (legacy rows, N≥2, unsaved id
  are hunted by every review already), never a restated acceptance criterion (promote it instead); `[]`
  means checked and found none. It is in the design doc the user sees at G2/G3, with no separate approval
  round; after G3 it is append- or annotate-only. Rule: `${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md`.
- **Deletion list (#171)**: when a redesign reduces scope, list every behaviour, check and file it removes, each
  with the owner decision that justifies it (a `D<n>`, `E<n>` or criterion id). "No longer used" needs the search
  that shows it. Anything not on the list stays.
- **Tradeoffs & alternatives**: at least one alternative considered, with why the chosen one wins.
- **Constitution fit**: layered separation (Controller/Service/Repository/DTO); depend on interfaces;
  business logic **inside the domain** (no anemic model). See
  `${CLAUDE_PLUGIN_ROOT}/docs/engineering-constitution.md` (#3, #7).
- **Risk & data**: schema/migration impact, authz/ownership rules, failure modes.

### Split the architect by axis on large/cross-cutting/full-stack designs
One architect over a wide change produces a shallow doc and misses the seams. For a cross-cutting or
full-stack change, run **N architects in parallel, partitioned by axis** — e.g. *trigger/flow/store* vs
*data adapter*, or *frontend contract* vs *backend endpoint* vs *migration* — each with an **exclusive
slice** and each required to **state the seam contract** it exposes to the others (function names,
input/output types). Then **one** critic reviews the **union** of their docs (it must, so it catches
*inter-axis* contradictions — mismatched seam signatures, one axis's "no schema change" colliding with
another's "persist a new field"). This is the design-stage analogue of `sc-implement`'s partitioning:
same "exclusive slices + explicit seams" discipline, applied to the read-only design. Keep it to one
architect for a single-axis change — splitting there is pure overhead.

### Bake-off — N candidates competing on the same problem (optional, off by default)
Splitting by axis is *partition* parallelism: exclusive slices meant to fit together. The opposite shape —
N agents attacking the **same** problem from different stances, a judge panel picking a winner, the
runners-up's good ideas grafted in — is worth its N× cost only when the solution space is genuinely wide,
the tradeoff section honestly cannot rank the options on paper, and being wrong is expensive (a novel
algorithm, a boundary that will be hard to move). **The operator asks for it; there is no automatic
trigger** — all three conditions are judgments an agent would be making about its own work. Tier L (Tier M
only with a stated reason), **design-only and read-only** (a comparison that needs a measurement is a spike,
and a spike is its own cycle), and it never replaces the critic or G2/G3.

Two things decide whether the run was worth anything, so both are built in rather than asked for: all N
candidates are spawned in **one fan-out, each with only its own output path**, and the judging criteria are
written into `state.bakeOff.criteria` **and printed before that fan-out**. Every candidate runs at the same
resolved model and effort, or a stance can lose for having been routed cheaper. Full procedure — stances,
the judge panel, synthesis, and how synthesis goes wrong — in `${CLAUDE_PLUGIN_ROOT}/docs/bake-off.md`.

## Design review (critic)
A separate agent attacks the design (the **union** of all architect docs when the axis was split, or the
**synthesized** doc when a bake-off ran — synthesis is new work and has not been reviewed as a whole):
- Hidden assumptions, unhandled failure modes, contract mismatches, security/authz gaps, scaling/N+1.
- **Entry-path inventory** (when the trigger under *Entry-path inventory* applies): check the design's
  entry-path inventory against the code itself — grep the route/screen name and list its real call sites,
  links and redirects — and flag any entry path missing from the inventory or lacking a criterion (arrival
  state/params, back/close behaviour). The design doc is the claim under test, not the evidence.
- **Claim evidence**: every load-bearing claim about existing code or dependencies (a library internal,
  code outside the change, an external API contract, a persisted data shape) needs its evidence
  (`${CLAUDE_PLUGIN_ROOT}/docs/claim-evidence.md`); open the cited line rather than trust the sentence. An
  unevidenced one, or a citation that does not say what the claim says, is an objection.
- **Review focus**: an entry that names a generic class instead of this feature's input, restates a
  criterion, has an `uncovered` without its citation (open it — a test that already drives the input means
  the entry is wrong), is a logic item planned for an `n/a` pin (`n/a` is only for a layout, copy or config
  item), or a likelier input the list left off is an objection (`${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md`).
- **Deletions and relaxed rules**: a removal without a justifying decision on the deletion list is an objection
  (#171). So is a design that removes or loosens an existing block with no `state.relaxes` entry whose `decision` is `relax` (#166).
- **Inter-axis seam mismatches**: when architects were split, the critic's first job is to check their
  seams line up (names, signatures, who-owns-what) and that no two axes made contradictory scope
  assumptions.
- **Scope discovered here loops back.** If the critic (or an architect) finds the change actually needs a
  stack/axis PREFLIGHT didn't classify — a mobile-only design that turns out to need a backend endpoint —
  that is a **re-classification event, not an in-stage patch**: tell the orchestrator to re-run change-nature
  + model routing (Stage 0.4) and add the missing implementer axis, then finish the design for the true scope.
- Return a list of objections. Iterate design ↔ review until the list is **empty**.

### Repeated critic rounds — the delta mode
A late owner answer different from its default reopens sc-design in delta mode for that decision only.
The architect and critic read only changed sections and cited lines for this decision delta.
The >40% full-round rule does not trigger for a decision delta.
If the answer changes scope, G1 re-runs for the delta first.
List every open or merged PR built on the default; audit each or file an issue, never silently leave one.
Each decision-delta reopen round increments the design gate in `state.loops` by one, like any other round.
At the one loop cap, continuing requires a loop-cap extension in `pendingDecisions`; no separate counter.

A round after the first re-reviews **what changed**, not the whole design again. Re-reading every section
re-pays round 1 for text nobody touched, and a critic with no memory of the last round re-raises points the
user already settled. Each round is recorded in `state.designReview.rounds` (shape:
`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md`). Unlike sc-review's delta pass, this critic does see the
architect's answers — a design has no test to settle a fix, so the answer is the claim under test, checked
against the section it points to.

- **Snapshot every round.** Before the critic reads round *n*, copy the design doc to
  `<artifact dir>/design.r<n>.md` and record the path, so the diff is mechanical, not remembered. A split
  design's union is concatenated in a fixed order — round 1's architect slice order, each slice under its
  heading — so the order alone never makes a diff. Rounds are numbered on from the last one, a loop-back
  included.
- **A round is recorded only from a finished critic report.** The critic's output is authoritative for its
  round: every objection it lists is `open`. Between rounds the architect answers each one —
  `fixed: <where>` or `disputed: <evidence>` — and those answers are input to the next round, never a status
  written into the round being gated.
- **Every round after the first gets three inputs**, whatever its mode: the design diff since the last round;
  the last round's objections with the architect's answers; and the decisions the user confirmed
  (`state.designReview.decisions`), which **are not to be reopened**. A decision is recorded only from the
  user's own turn, their words verbatim (`by: "owner"`), with `state.route.ownerPresent === true` (asked, as
  any route may, by asking); an agent's summary is not one, and with no owner present no decision is
  recorded — the critic's objection stays. A critic that believes a confirmed decision is wrong asks the user
  once (`decisionQuestions` in the round record): "reopen" turns it into an `open` objection, "keep" closes
  the question, and no owner answer leaves the decision standing and the question on the record.
- **Three jobs, one critic**: (1) rule each prior objection against its answer — `resolved` only when the
  fix holds in the changed section (open it, not the account), `withdrawn` with the reason when a dispute
  holds, else it stays `open`; (2) attack the changed parts as a first read would; (3) check the changed
  parts **against the unchanged ones** for new contradictions — a renamed field, a moved boundary, a scope
  assumption one section now breaks.
- **Same model and effort** as round 1 (`state.models['design']`, `state.effort['design']`). Delta narrows
  scope, never judgment.
- **Run a full round instead** — the critic re-reads the whole doc, still with the three inputs — when: the
  user or orchestrator asks; the diff changes **more than 40% of the design doc's lines**
  (`changedShare` = added + deleted lines from `git diff --no-index --numstat` of the two snapshots, over the
  larger snapshot's line count); the change reaches an axis or seam no previous round read, or changes a seam
  signature or contract another axis relies on; a bake-off synthesis replaced the doc; the stage is re-entered
  after G3 passed (a loop-back); or the previous snapshot is missing. The reason goes in the round record.
  A decision-delta reopen is exempt from both the >40% and post-G3 re-entry full-round triggers;
  it reads only changed sections and cited lines.
- **G3 reads the last finished round**: zero `open` objections in the critic's own output — an architect's
  `fixed` or `disputed` answer that no later round ruled on is still `open`.
- **Log every finished round** as a G2/G3 row whose evidence is `critic round <n> · delta|full · <k> open`:
  `pass` at zero, otherwise `fail (loop n/3)`, counted against the gate's loop cap as before
  (§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Gate log).

## Gate G2/G3 (to advance to `sc-tdd`)
- G2: interfaces are specified concretely, and `state.reviewFocus` is written (`[]` when checked and empty).
- G3: the critic's unresolved-objection list is **empty** (not "addressed later" — resolved): the last
  entry of `state.designReview.rounds` is a finished critic round with no `open` item — an unruled
  `disputed` answer counts as `open`.
- **Cross-artifact check**: after the critic's last round, sc-design's latest `state.crossArtifact` entry
  is `clear` or `n/a: <reason>` — design notes, acceptance criteria and G1's Q&A record, checked by someone
  other than the writer; a fix after G3 re-opens the critic (`${CLAUDE_PLUGIN_ROOT}/docs/cross-artifact-check.md`).
- Set `gates.G2 = pass`, `gates.G3 = pass`. On unresolved objections, loop within this stage
  (respect the orchestrator's loop cap).

## UI-only changes
For a pure UI change (new component/screen, no new domain logic), this stage and `sc-implement` merge
naturally under a **designer**: the "design" is the component/interaction design, produced alongside the
code. Keep the critic pass (accessibility/contract), but don't force a separate READ-ONLY architecture
doc for a widget.

### Entry-path inventory — every way into a screen
**Trigger (defined once, by content):** the change adds, removes or moves an entry point, or changes a
screen's arrival state, params, or back/close (or the platform's dismiss) behaviour. Anything else — copy,
styling inside one screen — skips this.

A design that restructures a screen, tab or window tends to assume one way in, and the way it forgot is
often the primary one (a real run reworked a tab and the critic later found the bottom-tab button itself
was missing). Entry paths are factual premises: they decide the default state, how params are handled and
what back/close does, so each acceptance criterion hangs off one. When the trigger applies, the design
includes an **entry-path inventory**, built from the code (grep the route/screen name), not from memory:
- **Direct controls**: nav buttons, tabs, menu items, window/launcher entries.
- **Deep links and external opens**: URLs, app links, notification taps, shortcuts, file/protocol handlers.
- **Links from other screens**: every call site that navigates to it.
- **Programmatic navigation**: redirects, guards, post-action navigation (after save/login/delete), restore
  of the last route on relaunch.

Give each path one acceptance criterion: the state and params it arrives with (including none), and what
back/close (or the platform's dismiss) does from there. Call sites that share the same arrival state/params
and back/close behaviour may share one criterion, with the sites listed. A path the design deliberately
removes or leaves unchanged is listed too, with that stated, so a silent omission can't hide among them.

Append to `state.criteria` with the next unused `C<n>` id and `source: "design-derived"`; keep existing ids.
The criteria are appended to the acceptance criteria G1 recorded in this cycle's state file (and to the
artifact the G1 log row names, if any), each marked `design-derived`, so `sc-tdd` (G4) and `sc-ship`
(G11/G12) pick them up. They are listed in the design doc the user sees at G2/G3; there is no separate
approval round.

### Design-consistency gate — reuse before create
Consistency isn't a review afterthought; it is decided **here**, when the UI change is designed. A crude,
uncoordinated surface — three different empty states, a bespoke spinner where a progress component exists,
ad-hoc spacing — is almost always "invented instead of reused." So for any UI change the design must:
- **Consume the project's design source of truth.** If the overlay declares one (`design.tokens` /
  `design.components` — a token file, a component inventory, or a design-system doc), read it and design
  against it. Absent an overlay entry, **inventory the repo's existing tokens/components first** and design
  against those. Never design a screen in a vacuum.
- **Reuse before create.** Color, spacing, type scale, empty/loading/error states, progress indicators,
  icons — resolve each from an existing token/component. A **new** visual primitive is allowed only with a
  one-line justification of why no existing one serves it. "It was faster to inline it" is not a
  justification — that is exactly how a surface fragments.
- **Name the canonical pattern** the change should use for each recurring surface (empty/loading/error,
  metric, progress), so the implementer wires the shared one, not a new copy.

- **Reuse check before any new component or token** — done here, at design time, against the declared
  design-system doc (`design.guide`, plus `design.tokens` / `design.components`): list each primitive the
  change needs and the existing one it reuses, or the justification above. The designer lens re-checks it
  in review as a backstop, not as the first time anyone looked. With a `visualCheck.designTool`, its
  `shape` step may draft the UX plan against that doc (adapter table:
  `${CLAUDE_PLUGIN_ROOT}/docs/visual-check.md`); without one, the designer prompt does.

Framework-agnostic: the overlay supplies *which* tokens/components exist; this gate enforces *reuse* of
whatever they are. It is the design-time origin of the `designer` review lens's anti-patterns (sc-review).

## Fail-closed hooks are a parallelization hazard
If the repo has a **fail-closed turn-end hook** (an i18n-symmetry gate, a lint/format gate that blocks a
turn until satisfied), it will block **parallel** implementers — each agent's turn fails on the shared
resource. Identify such hooks at design time and plan to **pre-register/freeze** what they guard (e.g. add
the needed i18n keys symmetrically) in the serial foundation step (`sc-implement` Wave 0), so the parallel
waves never trip them.

## Model routing
architect + critic run at the **high** tier; upgrade to **top** if PREFLIGHT flagged this change as a
schema migration or public-API/architecture-boundary change (see the orchestrator's model routing).

**Pass `model = state.models['design']` and `effort = state.effort['design']` on the architect(s), every
bake-off candidate, every judge lens and the critic** — both were resolved at PREFLIGHT (tier + risk
upgrade). Never rely on the agent type's defaults (§core 6); in a bake-off an unpinned spawn does not just
cost the wrong amount, it decides the winner.

**Telemetry**: when you set `gates.G2`/`G3` in state, append this stage's row to
`state.telemetry.stages['design']` — the resolved tier, model and effort, plus whatever usage the host
actually exposed (tokens/cost/wall-clock) and `null` for what it didn't. When a bake-off ran, the row also
carries `candidates` (the count) and `stances`, so an N× design stage reads as N× in the cost readout
instead of as one ordinary row. **Never estimate a figure.** The
run's cost readout is assembled from these rows at G13 (§`${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md` — Cost readout); a stage that writes no
row is simply absent from it, so the readout under-reports rather than lying.
