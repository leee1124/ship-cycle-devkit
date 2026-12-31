---
name: sc-review
description: Stage 5 of ship-cycle. Independent code review, sized by risk — one combined reviewer on an ordinary change, added lenses (security, algorithm, designer) where risk calls for them, and the full set with a spec-blind "cold" lens on large or high-risk ones — checking named anti-patterns and real-world state (legacy rows, N≥2, unsaved-id). Blocks the PR until zero Critical/High findings survive verification.
---

# sc-review — independent code review (Stage 5)

On a design-only route (`state.route.kind = "design-only"`) there is no code and no PR: this stage is never
entered, G8 is `n/a: route — design-only route`, and the critic is the independent review
(`${CLAUDE_PLUGIN_ROOT}/docs/design-only-route.md`).

**No diff to review** (existing code, a whole repository) → follow `${CLAUDE_PLUGIN_ROOT}/docs/review-only.md`, not this page's gate.

**No PR without a passing review (§core 1).** First set `state.risk` again from the real diff, then run the
**effective lenses**: `state.route.lenses` ∪ what size and risk call for (on Tier S and M one `combined` reviewer plus
the risk-matched lenses; on Tier L or a full-set tag the full set) ∪ the overlay `changeNature[].reviews` of every
nature in the current `state.nature`, a nature added mid-cycle included.
**Read `${CLAUDE_PLUGIN_ROOT}/docs/review-routing.md` now**: the tags, the sets, what `combined` owes and the rule
for a cycle started before 0.3.58. Several reviewers run as **separate agents in parallel**, each blind to the others.
For a UI nature the `designer` lens joins — its accessibility checklist is an outcome, never dialed away by Tier S or
a route (`${CLAUDE_PLUGIN_ROOT}/docs/visual-check.md`).

## What every reviewer reads

The checks, the lens checklists and the output shape are in `${CLAUDE_PLUGIN_ROOT}/docs/review-checklists.md`. Read it now, on
every review, and give each reviewer that path with the names of its lenses.
<!-- part: docs/review-checklists.md -->

## Lens budget

When effective lenses exceed `state.budget.maxLensAgents`, merge them into fewer agents with named checklists.
Security, data integrity, a11y for UI and cold floors stay as checklists — never dropped. Cold is a floor only where
the set includes it.
A lens added by a risk tag is never merged into `combined`; over the cap with nothing else to merge, ask the user (a
pending decision), never drop it.
The cold lens stays its own agent, spec-blind; never merge it with a spec-aware lens.
If the cap cannot preserve both independence and every floor, stop for a routing decision; floors win.
Print which lenses run in each agent with PREFLIGHT routing and show the merge at G1.

The budget merge above overrides one-agent-per-lens dispatch; every named checklist still runs.

## Running the lenses (agent mapping + fallback)
Lens names are **roles, not fixed agent types**. Map each to whatever your environment provides, and
**verify the agent type exists before spawning** — and treat a lens that errored, was never spawned, or
returned nothing as **undetermined, not clean**: zero findings counts toward G8 only from a lens that
actually ran (§core 2).
 If no dedicated reviewer exists for a lens (many setups
have no `performance-reviewer`/`algorithm-reviewer`), spawn a `general-purpose` (or `code-reviewer`) agent
with that lens's anti-patterns pasted in as the focus — **never skip the lens or abort on a missing agent
type**. Lenses are read-only, so fan out in parallel; any heavy job a lens launches (a full suite, a
build) runs under overlay `env.heavyLock` per `${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md`, and the lens
prompt carries that rule. No `heavyLock` on a small host: run heavy-launching lenses sequentially. A lens
whose lock wait times out is **not run** (like a killed lens), never a pass.
This parallel default yields to the host: once it has **killed a background job for memory**, run the
remaining lenses **sequentially**, and **never auto-relaunch a job the host killed** — report it and let the
user decide. A killed lens counts as **not run**: G8
is not met until it has run to completion or the user has explicitly waived it.

**Pin the model on every lens spawn (§core 6):** read `state.models.review` and pass it as `model=` on each call,
never a name from memory and never the agent type's default. Before fanning out, say that model in one line.

## External / foreign-agent review — async (overlay-declared, opt-in)
A **different agent or model** run out of process: it takes tens of minutes and is polled, not awaited.

**Read `${CLAUDE_PLUGIN_ROOT}/docs/external-review.md` when** a nature's `reviews` names `external:<name>`, a `state.reviewJobs` entry
exists, or `state.gitFreeze` is active. It holds the launch order (freeze → snapshot → release → write-ahead →
launch → poll), the **git-write freeze** (no commit, checkout, rebase or worktree removal while a reader is on
the live tree), what to do when the tree moves, and the terminal states and fallbacks. Without a declared
external reviewer every lens is in-session and none of it applies; one never replaces an in-session lens.
<!-- part: docs/external-review.md -->

## Verify findings (avoid false positives)
For each Critical/High, spawn an independent check that tries to **refute** it (does the code path
actually reach the bug? is it already mitigated elsewhere?) and opens the cited evidence for the claims the
finding rests on. A refutation is itself a load-bearing claim: it must cite its evidence, or the finding stays
undetermined at its claimed severity. Keep only findings that survive. Scale the
count of refuters to the size tier (§ship-cycle Stage 0.2 — Change-size tier): Tier S runs no verification
fleet — but **never to zero on a surviving Critical/High**, which always gets at least one refuter.

## Triage — fix here, or file and link (§core 5)
§core 5 fixes the *disposition* of an out-of-scope defect ("found, filed, not fixed here"); it does not
make the actually-hard call: of the findings that survived verification, **which belong to this change?**

**Three questions. Any "yes" → fix it here. All "no" → file it and link it.**
1. Is the finding **reachable through the lines this diff touched**? (A "no" on this or Q2 for a
   Critical/High needs a `path:line` — an uncited "no" is a load-bearing claim without evidence.)
2. Does **this change make it worse** — introduce it, or amplify an existing instance?
3. Is it a **precondition for an acceptance criterion** of this change (§sc-brainstorm, in state)? On a
   Tier S run, where brainstorm collapsed to a one-liner, read the criteria from `state.goal`; if none were
   stated the answer is **no** — an absent criterion is never a yes.

Everything else is filed to the tracker with a **one-line rationale** and referenced from the PR body as
`Refs #NN` (sc-ship asserts the token). "File it" is a real outcome, not a soft skip: an unfiled finding
is a dropped one, which §core 5 rules out as firmly as fixing it here.

**Triage runs at `high` effort on every tier** (§`${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md` — Effort).
Record each finding's
disposition (fixed-here / filed-as `#NN`, or for a Low not worth doing `declined: <reason>`, §convergence.md) in the
review artifact so G8 and sc-ship can both read it. An out-of-scope
**security** finding whose tracker others can read is `reported privately` instead (to the user, or the project's
private channel): that is a disposition at G8 and G12 too.

**Implementer concerns are items to verify.** A `DONE_WITH_CONCERNS` concern that sc-implement recorded as
not correctness/scope (§sc-implement — Route the implementer's status) is listed in the review brief — the
lenses' brief, not the cold lens's, which stays spec-blind — as an item to verify. Each gets a disposition
(fixed-here / filed-as `#NN`) in the review artifact like any finding.

**Wave-check items are items to verify, too.** Every `unresolved` entry of `state.waveReviews`
(§`${CLAUDE_PLUGIN_ROOT}/docs/wave-check.md`) goes into the same lenses' brief by the same mechanism — not
the cold lens's — and gets a disposition (fixed-here / filed-as `#NN`). Each `refutedItems` entry is listed
too, as "previously flagged, refuted at wave N — confirm": a refutation from a tier cheaper than G8's
never drops a Critical/High, which also stays unresolved for G8. A wave check that found nothing,
or was skipped by the route, reduces no lens: G8 runs the full fleet either way.

**Unverifiable-from-diff items are dispositioned before G8.** Every `state.unverifiable` item — from the
cold lens (`combined` where none runs), the delta pass or a wave check (§`${CLAUDE_PLUGIN_ROOT}/docs/unverifiable-from-diff.md`) — is
settled with evidence after the lenses ran: by this triage at `high` effort, or by a scoped pass of a
spec-anchored lens on the same model and effort as that lens at G8 (the review-focus Verify rule).
The outcome is recorded in the item's `disposition` and the review artifact: `confirmed → finding #<n>` (a
finding with a severity — refuter, floors and triage as usual), `cleared: <cited reason>`, or, when neither
can be evidenced, `owner-decision: <the owner's words>` — only with `state.route.ownerPresent === true` and
the owner's answer verbatim as a human user turn, after stating whether the item falls under the
data-integrity or security floor (if so, "treated as High until shown otherwise"); no owner fails closed (a
floor item blocks G8, any other goes on the pre-merge manual gate as `manual-gate`). An item whose `needs`
the reader could have read from the repo is a lens miss: `confirmed`, `parked: true`. Passes ride on
`loops[G8]`. Never silently dropped, never auto-promoted; no
disposition goes back into the cold lens's context.

**Review-focus items are verified after the compare.** Every `state.reviewFocus` entry whose `cold` reads
`raised: false` or `pinHolds: false` (§`${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md`) surfaces after the
parallel lenses ran, so it never waits for their brief: a scoped second pass of a spec-anchored lens
(quality or algorithm, on the same model and effort that lens ran with at G8 — risk upgrade included,
§Model routing) on just these items, or this triage at `high` effort, verifies each and records who did,
with `verify.evidence` it opened itself, in the entry's `verify`. Outcomes sit in the review artifact
beside the other dispositions: `covered: <pinnedBy>` (the pin holds and drives the input — verified, not
fixed-here, never sent to the delta pass), or, for a pin that does not hold — a finding — fixed-here /
filed-as `#NN`; a fixed pin is shown failing against the pre-change tree (`verify.pinFixedBy`).

## Re-review after fixes — the delta pass
An edit after the first review — including a live-visual-loop tweak during a re-show, G9 or G11 — comes here:
delta re-review, then G5–G7, counted against the loop cap (`${CLAUDE_PLUGIN_ROOT}/docs/visual-check.md`).
`state.budget.deltaReReview: "high-only"` runs G8 delta re-review only after Critical/High fixes.
Medium/Low-only fixes instead get the fixer's own verification plus the next gate.
`deltaReReview: "always"` or absent keeps the existing delta rule; structural full-review rules still apply.
With `state.budget.reReviewTier: "by-severity"`, Critical/High fixes use the review's tier;
Medium/Low-only fixes use one tier lower when a delta runs; at the lowest tier, keep that tier.
`reReviewTier: "same"` or absent keeps the same tier; this dial overrides the same-tier default below.
Medium+ still open at the loop cap → stop; the budget never weakens this condition.
Only Low left at the cap, or a defect class seen a second time → `${CLAUDE_PLUGIN_ROOT}/docs/convergence.md`.

A re-review of fixes for findings you already have is **not a second full review**. Scope it to what moved:

- **Input:** the fix diff — `git diff <sha the last review read>..HEAD` — plus the prior findings list.
  Record HEAD's sha in the review artifact when a review starts, so the delta is mechanical rather than
  remembered. If history was rewritten since (rebase, amend) and that sha is no longer an ancestor of
  HEAD, the delta cannot be trusted: run a full re-review.
- **The prior findings are input to check, not a spec.** Do not hand the delta reviewer the design doc,
  the acceptance criteria or the author's account of the fix — that keeps it a cold lens. "Diff-only"
  means no spec and no author narrative, not no repository: when a finding's defect sits outside the changed
  hunks, the reviewer reads the surrounding code to judge whether it is resolved.
- **Two questions, one lens:** (1) is each prior Critical/High, and each finding dispositioned
  *fixed here* (§Triage), **actually resolved** by the fix, not just touched? (Findings *filed as #NN*
  have nothing to verify here.) (2) did the fix **introduce a regression** in the lines it changed or the paths it reaches?
  What it cannot settle from the fix diff it returns as unverifiable-from-diff items (`source: "delta"`),
  dispositioned before G8 is re-judged (§Triage).
  Run it as the **cold lens** (diff-only, assumes nothing) — fixes are written by the author who missed the
  original defect, so the independent view matters more here, not less.
- **Review-focus items reach it as code locations only** — the `path:line` of the pin or the fix, never
  an entry's `input` or `expected` text (§`${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md`); a `covered` entry
  does not reach it at all. For these the delta pass checks only whether the pin or fix introduced a
  regression; resolution is proven by `verify.pinFixEvidence` and the pin's passing run at G11.
- **Same tier, same model pin** as the review it follows (§Model routing). The delta pass is narrower, not
  cheaper in judgment.
- **Escalate to a full re-review** instead when the fix: reaches files or modules the first review never
  read; changes a contract, schema or persisted shape; or answers a **design flaw** (that loops to
  `sc-design`, and the redesigned change gets a fresh review). A fix that changes a contract, schema or
  persisted shape, or otherwise adds structure, goes through sc-design before the full re-review. Whether
  it does is not left to judgment: the red-gate structure test decides it, on the fix brief before any
  implementer is dispatched and on the fix diff after (§`${CLAUDE_PLUGIN_ROOT}/docs/red-gate.md` — A fix
  that adds structure goes to sc-design first).
- **The risk floor still holds.** The delta pass gets the tag table of review-routing.md, not `state.risk`, and returns
  `Risk seen` for the fix diff. Run on the fix diff the lenses of each of those tags and of each `state.risk` tag whose
  area the fix touches. A tag new to `state.risk` is a basis rise, handled as for `combined`.
- **External/async reviews (§above):** a relaunched external review of a fix follows the same scope — give
  it the fix diff and the prior findings, not the whole branch — unless an escalation condition applies.
- A delta pass counts against G8's loop cap like any re-review (one exception: the fix-verify pass,
  `state.fixVerify`, §convergence.md — Small leftovers). Its findings get dispositions (§Triage)
  exactly like the first pass's.

## Gate G8 (to advance to `sc-qa`)
The sibling guard check (§ship-cycle Stage 0.9) runs before G8 is judged, on the current base.
- **0 Critical/High** after verification. Address survivors in `sc-implement`, then re-review — a
  delta pass (§Re-review after fixes) unless an escalation condition calls for a full re-review.
- **No `state.reviewJobs` entry is still `running` or `launching`**, and `state.gitFreeze` is released. An
  in-flight job means the gate has not been judged yet — wait for it, cancel it as `superseded`, or record
  its terminal status; never set G8 while a review you launched is still reading. A `timeout`/`failed`/`auth-failed`/`refused` job
  does not block G8 (the in-session lenses carry it) but **must** be on the pre-merge manual gate with its
  elapsed wait; a `superseded` one goes on neither, because it was replaced rather than skipped.
- **Every removed or loosened guard is accounted for** (§Every review checks) — the check ran and its result is in
  the review artifact.
- **Every finding carries a recorded disposition** — *fixed here*, *filed as `#NN`*, *reported privately* or, Low only, *declined* with a reason (§Triage). A findings
  list with no dispositions does not pass; sc-ship re-asserts this at G12, and an assertion that quantifies
  only over the findings *marked* filed would pass vacuously on an artifact that was never triaged.
- **Every implementer concern handed to review has a disposition** — the `DONE_WITH_CONCERNS` items from
  `state.telemetry.implStatus` that skipped the fix round (§Triage); one without a disposition fails G8.
  The same holds for every unresolved wave-check item in `state.waveReviews` (§Triage).
- **Every `state.unverifiable` item has a `disposition`** — confirmed (and then a finding like any other),
  cleared with a cited reason, an owner decision from an owner present, or (non-floor, no owner)
  `manual-gate` (§Triage); one without fails G8, and a floor item with no owner answer keeps G8 blocked.
- **Every missed or uncovered `state.reviewFocus` entry has a `verify` outcome** (§Triage) — and a
  fixed-here one its `pinFixedBy` with failing-first evidence; when the cold lens ran on a non-empty list,
  every entry has its `cold` record, taken after the frozen blind pass; when none ran, every entry has its `verify`.
- **No unconfirmed decision change (#150):** a `state.pendingDecisions` entry with `kind: "post-gate-change"`
  (a G1 decision or G3 rule changed after its gate, §ship-cycle — Asynchronous owner decisions) and
  `answeredAt` still null blocks G8; the recorded default cannot waive it. Ordinary async-owner G1/G3 entries
  (no `kind`) keep passing on their recorded default as before. See also the G1/G3 alignment item above.
- **`Risk seen` is checked**: where `combined` or a delta pass ran, its `Risk seen` line is present, and every tag in
  it is in `state.risk` with its lenses run; a missing line fails G8. Where no delta pass follows a fix (the
  fix-verify pass, `high-only`), whoever checks the fix gets the tag table and returns `Risk seen` under the same rule.
- If a finding is a **design flaw** (not an impl bug), loop back to `sc-design`, not `sc-implement`.
- **UI nature**: the designer lens ran (a11y floor — never dropped), and the cold lens hunted
  losing-variant leftovers in the diff **without being handed** `state.visualCheck[<nature>].cleanup` — no
  variant label, no file only a losing prototype used; when no cold lens runs, the designer lens does it.
- Set `gates.G8 = pass` (or `fail` on a loop-back), `state.gateTrees.G8` (the reviewed tree identity,
  §`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Tree identity) and loop count in state (respect the
  orchestrator's loop cap).

## Model routing
The combined reviewer and security/quality/algorithm review run at the **high** tier; upgrade the matching lens to **top** for
high-risk changes (auth/payment → security; complex algorithm → algorithm). style/designer may run lower.

**Effort scales with the size tier, it is not pinned at the top** (§ship-cycle Model routing → Effort):
`xhigh` for the final adversarial lens on **Tier L only**, `high` on Tier M, `medium` on Tier S. The two exceptions that never scale down: **triage** (above) and the security lens's fail-closed
model pin.

**Pass `model = state.models['review']` and `effort = state.effort['review']` on every lens agent** (§core 6).

**Security-refusing-model guard.** If PREFLIGHT set `models["review.security"]` (overlay
`modelRouting.securityReviewModel` — §ship-cycle Stage 0.7), spawn the **`security`, `authz` and `combined` reviewers
with that model**, not `models['review']`. Some models refuse security analysis and a review routed to one
silently no-ops; this pin guarantees the security lens runs on a model that will actually do it.

**Record the gate** with `${CLAUDE_PLUGIN_ROOT}/scripts/cycle-state.cjs` (state and log row in one call).
**Telemetry**: when you set `gates.G8` in state, append this stage's row to
`state.telemetry.stages['review']`: the resolved tier, model and effort, plus the usage the host exposed and `null` for the
rest. **Never estimate a figure** (§`${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md` — Cost readout).
