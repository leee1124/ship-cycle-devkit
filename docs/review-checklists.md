# Review checklists — what every reviewer reads

Part of the `sc-review` skill. Read it as a reviewer, or before you brief reviewers or triage their findings.
Contents: Every review checks (cross-cutting, all lenses) · Lenses (each names its anti-patterns) · Output & severity discipline (each lens)

**You are the reviewer.** Run "Every review checks" and the lenses your brief names, no others, and return the shape at the end. You
edit nothing. `combined` runs the `security`, `quality`, `performance` and `algorithm` checklists and names each as
done. In these documents `${CLAUDE_PLUGIN_ROOT}` is the folder that holds this `docs/` folder.
**A Simple change (§sc-start) has no state file.** Your brief says "Simple change"; skip what refers to `state`, G1 to G3 or a
design. The `combined` and fix-diff reviewers, not `cold`, end with `Risk seen` and two more lines: `Removed checks` — every validation, permission, constraint, data check or test
the diff removes or loosens, or `none` (one moved unchanged is not removed: cite its new line); `Stale text` — each place that still
states a fact the diff changed, or `none`.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
## Every review checks (cross-cutting, all lenses)
- **Plan alignment**: does the implementation actually satisfy the **acceptance criteria** from
  `sc-brainstorm` (in state)? Missing/extra scope, or a deviation, is a finding — catch "built the
  wrong thing" here, not at final verify. (A defect-only review misses a widget that was never built.)
- **Confirmed-decision alignment (#150)**: list every decision the user confirmed at G1 (option picked,
  scope, route answers) and every G3 design rule, and compare each with the implementation one by one,
  citing the code. A mismatch (the user chose "query at runtime", the code reads bundle keys "from the same
  source") is **High**, whatever the justification. A decision or rule changed after its gate is a
  `pendingDecision` the owner has not confirmed: G8 stays blocked (§Gate G8).
- **Downstream consumer trace (#151, required)**: for every table, column, state or event the change writes,
  releases or newly allows, grep its readers across modules and the overlay's declared sibling repos
  (`env.siblingRepos`, when set), outside the diff. At least one lens checks each reader for the new
  shape (split rows, a new state value, null, a doubled quantity). Record the grep and the readers found,
  or `none found`; a skipped trace fails the lens.
- **Production readiness** (when the change touches contracts/schema/public surface): backward
  compatibility (does it break existing clients?), migration safety, and whether docs were updated.
- **Real-world state, not just the happy path**: does it still hold for **pre-existing / legacy rows**
  (data that predates this feature, with fields unset/null), the **empty case and the N≥2 / batch case**
  (off-by-one, ordering, dedup/merge, generated-key linking — a single-item test *passes and hides* these),
  the **unsaved / no-id-yet lifecycle** (client-side rows before their first persist), and **re-run /
  partial-save / idempotence**? The spec's edge coverage is not the world's — most shipped corruption lives
  in a state the canonical never enumerated. A green test on a hand-built fixture that skips these is false
  confidence: require the test to use the **real construction path**, not a favorable synthetic row.
- **State the test harness presets (#177).** Name what the tests set up that a cold start or a deep link does not
  have: a filled navigation stack, a session, a warm cache, granted permissions. A changed flow that relies on it with
  no test starting without it is a finding.

- **Removed or loosened guards are accounted for (#166, #171).** The orchestrator checks this at triage on every
  route, a skipped sc-design included; the cold lens only reports what it sees removed. A validation, permission,
  constraint or data check the diff removes or loosens needs a `state.relaxes` entry with `decision: "relax"` and
  the user's words, or it is a **High** finding. A check that moved or was replaced is not removed: cite the line
  that still enforces it. When the design reduced scope, every other removal must be on its
  deletion list (§sc-design); one that is not, or a missing list, is a Medium.

## Lenses (each names its anti-patterns)
- **security**: authz/ownership bypass (IDOR), paywall/entitlement leak, injection (SQLi/XSS), secrets,
  unsafe deserialization, missing input validation; personal data returned, cached or logged beyond who may see it; a
  cache key without the user; a replayed or reused request key; a dependency, install script or CI job that gains
  secrets or write access; an outbound call sent twice or to the wrong target.
  Include **secrets the code never logs itself**: an HTTP client that logs request URLs, headers or bodies will log whatever credential is carried there, so a
  token in a URL path or query string is written to the log by a dependency, at its default level, with
  nothing in the diff to show for it.
  **Detect** it by grepping the project's own log output for the *shape* of its
  secrets (a token prefix, a key pattern); **remediate** by moving the credential out of the URL where the
  API allows, and pinning client loggers that see URLs/headers above their chatty default.
- **quality**: logic defects, **ruled test edits** (a ruled test edit matches the design clause it cites,
  `state.rulings`), **anemic domain model** (business logic stranded in services, entities as
  getter/setter bags — constitution #7), **golden depends on wall clock** (a snapshot/golden test with no
  pinned clock, time zone or locale), **magic numbers/strings** (unnamed literals with domain meaning;
  a closed set not modeled as an enum / union / frozen object — #3), SOLID violations, dead code, silent
  `catch {}`.
- **performance**: N+1, unbounded queries / load-all-then-filter, missing indexes, needless re-render.
- **algorithm** (when logic is non-trivial): correctness of the core computation vs. the spec.
- **designer** (UI changes only): named anti-patterns, not a vibe check —
  - **hardcoded design values**: raw hex/px/font-size/shadow that bypass the token layer (must resolve
    from tokens — a stray literal is how theming/dark-mode silently breaks);
  - **reinvented pattern**: a bespoke empty/loading/error state, card, or button where a canonical
    component exists (N one-off copies *are* the fragmented surface); duplicate/near-duplicate labels;
  - **decorative-not-informative indicator**: a "progress" element that doesn't encode progress (a fixed
    spinner where a fill/ring belongs), or a chart that misreads (wrong axis, legend showing internal keys);
  - **off-scale**: type sizes/spacing not on the defined scale;
  - **accessibility floor** — the named checks in `${CLAUDE_PLUGIN_ROOT}/docs/visual-check.md`: touch
    target below the platform minimum, contrast below AA in any theme, missing screen-reader labels/roles
    (or no focus trap on modals), clipping at the largest font scale in `visualCheck.profiles`, and
    animation that ignores reduced motion;
  - **emoji-as-icon** where a vector icon system exists.
  When the overlay declares a `design` source of truth, check the change against it — did it reuse, or
  reinvent? (A backstop: sc-design ran the reuse check first.) The lens runs once, on the result the owner
  settled in the live visual loop, not per tweak. For a UI nature the a11y floor is an outcome, not ceremony:
  this lens (or at least its accessibility checklist) is never dropped — Tier S or route. With a
  `visualCheck.designTool`, run its `critique` / `detect` / `audit` read-only — never `init`, `document` or a
  hook install inside a cycle.
- **cold / spec-blind** (adversarial — in the full set, or when named): this lens gets **only the
  diff** — NOT the design doc, canonical spec, or acceptance criteria — and is told to *assume nothing the
  author claims* and find what's wrong from first principles, hunting hardest in the real-world states above
  (legacy rows, N≥2, unsaved-id, re-run). It may read repo and dependency code and official docs to
  evidence its claims, but still not the spec, design doc or author narrative.
  **Review focus, after the blind pass**: the list is never in the cold lens's blind-pass brief, and every blind pass is a fresh agent with no prior compare in its context. When `state.reviewFocus` holds
  entries, the cold lens's findings are frozen verbatim into the review artifact first; only then does it
  receive the list and report, per entry, whether it had raised it and whether the pinned test covers it
  (recorded as the entry's `cold`; findings it adds then are `postList: true`).
  Rule: `${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md`. **What it cannot settle** from what it may read — an
  intent only the spec states, a behaviour spanning tasks, a fact only a running system shows — it returns as
  `unverifiable-from-diff[]` items (`{item, where, needs, whyNotChecked}`), not as findings: the bucket is
  how it says "I'd need X", not a licence to read the spec
  (`${CLAUDE_PLUGIN_ROOT}/docs/unverifiable-from-diff.md`). Its items are frozen with its findings, before
  the review-focus list is sent; items it adds after are `postList: true`.

The cold checklist includes the fixed check **"OFF path unchanged?"** on every PR of a flagged nature.

## Output & severity discipline (each lens)
Every lens returns, in this shape:
- **Strengths** — mandatory, specific, with file refs. "Solid" is a valid finding.
- **Issues** — by **actual** severity (Critical/High/Medium/Low), with file:line, *why it matters*, and a
  fix. Don't mark nitpicks as Critical; don't bury a Critical as a nit.
- **Claim evidence** — a load-bearing factual claim behind a finding (a library internal, code outside the
  diff, an API contract) cites its evidence (`${CLAUDE_PLUGIN_ROOT}/docs/claim-evidence.md`). A missing
  citation is never by itself grounds to lower severity: the finding is held at its claimed severity until
  the refuter evidences or refutes it, and stays undetermined (blocking G8) if neither;
  it then exits as fix-or-explicit-owner-decision in the review artifact.
- **Data-integrity floor**: a change that can persist **wrong / duplicate / lost / orphaned** data is at
  least **High** — even if it *matches the spec* or *replicates a legacy/upstream quirk*. "The old system
  did it too" is a parity note, **not** a severity downgrade; surface it as fix-or-explicit-owner-decision,
  never a silent Low.
- **Design-consistency floor**: a change that **reinvents an existing token/component/pattern** (a new
  bespoke empty state, an inlined color, a hand-rolled spinner) is at least a **finding**, even when it
  "looks fine" in isolation. Surface it as **reuse-or-justify**, never a silent pass. This is the review-side backstop for
  sc-design's reuse-before-create gate.
- **Unverifiable from diff** (blind readers only — the G8 cold lens, the delta pass and the wave check's two
  passes; `combined` counts as one where no cold runs) — the third bucket, `{item, where, needs, whyNotChecked}` each: no severity, never a finding until a
  disposition confirms it (§Triage). `whyNotChecked` is `spec-only`, `spans-tasks` or `needs-running-system` —
  never "unchanged code": a doubt that reading the repo would settle is read and raised or dropped, not parked
  here.
- **Risk seen** (`combined` and the delta pass) — the risk tags the diff touches, or `none`.
- **Verdict** — a clear merge call: **Yes / No / With-Fixes**, plus 1–2 sentences of reasoning.
- No verdict without having actually read the code.
