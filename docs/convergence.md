# When fix rounds do not converge

The loop cap (3 per gate, §ship-cycle — Pipeline) says when to stop. When they are not getting closer, "one more
round" is the wrong offer (#163). This applies
to the design critic (G3) and to review (G8), external reviewers included.

## Same defect class twice → sweep, not another point fix

A defect class is the shared cause, not the shared symptom: "identifiers compared without normalising", not
"long id fails". Name it in each finding's disposition. When a class appears for the **second** time in a cycle,
whatever the input that showed it, the next fix is not a point fix:

1. List every site that uses the pattern (`grep`, with the command and the hits in the artifact).
2. Write one failing test for the class — a table of inputs, the reported ones and their neighbours — before the
   fix (§sc-tdd). For a design finding, the sweep covers every section that relies on the pattern.
3. Fix all sites, preferably at one place they share. If that place is new shared structure, it goes to
   sc-design first (§red-gate.md — A fix that adds structure).

The re-review gets the sweep's list as locations to check.

## Say where each open finding came from

At the cap, and in any question about an extension, show each open finding with one origin:

| origin | meaning | what it suggests |
|---|---|---|
| `carried` | open since an earlier round | the fix is not working: another approach or sc-design |
| `introduced` | came in with the last fix | fixes are breaking things: smaller fix or less scope |
| `late` | older code of this change, only now found | the earlier rounds missed it: one more round may help |

Judge it from the diffs: a finding on lines the last fix diff touched is `introduced` unless the previous tree
already had the defect.

## What to offer at the cap

A cap question offers three options, with the origin table and the round's estimated cost:

- **extend one round**;
- **reduce scope** — drop or narrow the feature the findings sit on. Name what would go and which acceptance
  criteria change; chosen, it re-runs G1 for that delta, then a scope-reducing redesign with its deletion list
  (§sc-design). What was dropped is filed. `loops` is not reset: choosing it grants exactly one further round at
  the capped gate for the reduced change, recorded like an extension; if that round fails, ask again;
- **stop** — park the cycle.

After **two consecutive rounds with new findings on the same feature**, list `reduce scope` first and recommend
it. With no answer the default stays `stop`.

## Small leftovers

Every finding and every critic objection has a severity (Critical, High, Medium, Low). A **floor item** is anything
about security, authorization, data integrity or accessibility: whatever its severity it is never declined, and it is
open until a reviewer has ruled it resolved.

**Ask once, at G1 (#197):** what happens to leftovers at the G8 cap. Record the answer as `state.leftovers`:
`{ "low": "continue" | "ask", "medium": "fix-verify" | "ask", "by": "user" | "overlay", "note"?: <the user's words> }`. Critical and High always stop,
and that is not offered. Without an answer: overlay `loopCap.leftovers` (or its older
form, `lowOnly: "fix-verify"` = low `continue`), else `ask` for both. A later standing answer
from the user ("if only small things remain, fix them and go on") is written there too, their words in `note`.

**The fix-verify pass** closes small leftovers without another round: fix them, then have an agent other than the
fixer check that fix diff alone. It counts no loop. **Once per cycle for each of G3 and G8:** write
`state.fixVerify[<gate>]` before the fix starts; when it is already set (or an older `lowOnlyPass`), ask. An item the check rules not fixed, or a new
Medium or higher: stop and ask. A new Low is not fixed: filed at G8, noted in the design doc at G3 (no objection).

- **G3:** when a finished critic round leaves only Medium and Low objections, take the pass at once, not only at the
  cap (`state.leftovers` is for G8 only: here there is no code yet). The critic model rules each one on the changed lines, recorded as a
  round with `mode: "verify"`. All resolved → G3 passes. A changed interface, boundary or data shape is not a small
  fix: run a normal round.
- **G8 at the cap:** Low with `low: "continue"` and Medium with `medium: "fix-verify"` take the pass, then G5–G7 re-run
  on the new tree. Anything set to `ask` goes to the user. Before the cap, rounds run as usual.
- **Not worth doing:** a correct Low finding may be `declined: <reason>` at G8, with one sentence on the cost or risk
  of the fix against its benefit; the PR body lists it. Never for a floor item, and never for Medium or higher.
- **Filed as `#NN`** (§sc-review — Triage): nothing is left to loop on, and the gate can pass.
