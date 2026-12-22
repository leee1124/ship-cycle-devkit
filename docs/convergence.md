# When fix rounds do not converge

The loop cap (3 per gate, §ship-cycle — Pipeline) says when to stop. It does not say why the rounds kept
finding things, and "one more round" is the wrong offer when they are not getting closer (#163). This applies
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

## Only Low findings left at the cap

This is about G8. Low findings do not fail its severity condition, but each still needs its disposition. At the
cap:

- filed as `#NN` (§sc-review — Triage) → nothing is left to loop on, and the gate can pass;
- to be fixed here → ask the user, unless overlay `loopCap.lowOnly` is `"fix-verify"`. Then fix them, have an
  agent other than the fixer check that fix diff alone, re-run G5–G7 on the new tree, and continue without
  counting a loop — the one exception to the delta-pass count in §sc-review. **Once per cycle:** write
  `state.lowOnlyPass` before the fix starts; when it is already set, ask. If the check finds anything Medium or
  higher, stop and ask; a new Low it finds is filed, not fixed.

G3 has no such pass: it needs zero open objections, so at its cap the user decides, whatever the severity.
Medium or higher at the cap always stops.
