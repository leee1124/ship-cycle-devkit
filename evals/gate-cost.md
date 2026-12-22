# What each gate costs and catches (#191)

Measured on 2026-12-22 with `scripts/gate_stats.py` on the archived gate logs of one maintainer's machine: 37 cycles
from 2026-11-14 to 2026-12-10, across three projects, all run before 0.3.42. Run it again on newer logs before acting on this.

| gate | cycles | cycles that failed | pass rows | fail rows | fails naming C/H · only M/L · no severity | median minutes |
|---|---|---|---|---|---|---|
| G1 | 29 | 0 | 30 | 0 | — | 0 |
| G2 | 26 | 10 | 15 | 31 | 11 · 5 · 15 | 7 |
| G3 | 24 | 12 | 18 | 33 | 12 · 6 · 15 | 7 |
| G4 | 26 | 0 | 28 | 0 | — | 27 |
| G5 | 23 | 0 | 38 | 0 | — | 18 |
| G6 | 23 | 2 | 38 | 2 | 0 · 0 · 2 | 19 |
| G7 | 11 | 0 | 12 | 0 | — | 16 |
| G7b | 10 | 0 | 9 | 0 | — | 18 |
| G8 | 30 | 21 | 33 | 38 | 9 · 6 · 23 | 13 |
| G9 | 19 | 1 | 18 | 1 | 0 · 1 · 0 | 30 |
| G10 | 18 | 0 | 18 | 0 | — | 1 |
| G11 | 17 | 0 | 16 | 0 | — | 1 |
| G12 | 17 | 0 | 19 | 0 | — | 12 |
| G13 | 23 | 0 | 23 | 0 | — | 14 |

**How far to trust it.** Twenty rows named a gate but could not be read; `--unreadable` lists them, and at least two of
them are failures (one G3, one G9), so the fail counts are a lower bound. Severity counts only what the row says. Minutes run from the
previous row, so they hold the work of the stage and any wait nobody logged; gates in one row share the same time.
A gate that never failed may still have prevented something: an agent fixes a red build before it writes the row.

## Decision per gate

| gate | decision | why |
|---|---|---|
| G1 | keep | It records the user's agreement, so it has nothing to fail |
| G2, G3 | keep, merge the ids later | Half the cycles failed here, before any code existed. 55 of 65 rows name both ids |
| G4 | keep | The minutes are the writing of the tests. It never failed because a Red run is the expected result |
| G5, G6, G7, G7b | keep, one run and one row | 31 of 52 G5 and G6 rows name both. Separate ids still matter when only one is `n/a` or `checklist` |
| G8 | keep | Failed in 21 of 30 cycles, at least nine times on a Critical or High |
| G9 | keep, watch | The highest median time and one readable failure in 19 cycles. The route plan can already skip it; measure again |
| G10, G11 | merge later | Never failed and take about a minute each. One "docs and evidence" gate would do |
| G12 | keep | Never failed, but it is the last check before a merge that is hard to take back |
| G13 | keep the step | It is cleanup after the merge, not a check |

No gate is removed. The gates that never fail cost about a minute (G10, G11) or hold the stage's real work (G4 to G7b),
so dropping them saves little. The time goes into repeated rounds at G3 and G8, and 0.3.44 already changed those
(`docs/convergence.md`). The two merges rename ids that state files, hooks and older logs use, so they belong in one
change to the state format, not in a trim.

## State fields

`scripts/validate.py` already fails on a documented field that no skill or command mentions, so no field is unread in
the text. In practice many are never written. In 43 state files from the same machine, these fields existed in the kit
before the cycles ran and were still empty in every file, or in all but one:

| field | files with a value | in the kit since | candidate |
|---|---|---|---|
| `bakeOff` | 0 | 0.2.30 | remove, with `docs/bake-off.md`, if the maintainer does not plan to use it |
| `sizeEvidence` | 0 | 0.3.0 | move to the evidence cell of the G1 log row |
| `visualCheck` | 0 | 0.3.14 | keep: at least one UI cycle recorded it in the log only, so the rule to write it is what fails |
| `debug` | 0 | 0.3.20 | move to the gate log |
| `waveBarriers`, `waveReviews` | 1 | 0.3.19 | merge into one field |
| `releaseSmoke` | 1 | 0.3.6 | keep: needed only for release builds |
| `reviewJobs` | 1 | before 0.3.0 | keep: guards work running outside the session |

Fields added in 0.3.26 or later are left out, because the files are too old to judge them. The most common keys the kit
does not document are `pr` (16 files), `overlay` (11) and `worktree` (11, beside the documented `worktreePath`).
