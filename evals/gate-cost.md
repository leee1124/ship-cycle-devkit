# What each gate costs and catches (#191)

Measured on 2026-12-22 with `scripts/gate_stats.py` on the archived gate logs of one maintainer's machine: 37 cycles
from 2026-11-14 to 2026-12-10, across three projects, all run before 0.3.42. Run it again on newer logs before acting on this.

| gate | cycles that ran it | cycles that failed | pass rows | fail rows | fails naming C/H · only M/L · no severity | median minutes (rows timed) |
|---|---|---|---|---|---|---|
| G1 | 29 | 0 | 30 | 0 | — | 0 (11 of 30) |
| G2 | 14 | 10 | 15 | 31 | 13 · 11 · 7 | 7 (35 of 45) |
| G3 | 14 | 12 | 18 | 33 | 15 · 11 · 7 | 7 (36 of 50) |
| G4 | 25 | 0 | 28 | 0 | — | 27 (23 of 28) |
| G5 | 22 | 0 | 38 | 0 | — | 18 (29 of 38) |
| G6 | 22 | 2 | 38 | 2 | 0 · 0 · 2 | 19 (32 of 40) |
| G7 | 7 | 0 | 12 | 0 | — | 17 (8 of 12) |
| G7b | 6 | 0 | 9 | 0 | — | 34 (6 of 9) |
| G8 | 29 | 21 | 33 | 38 | 20 · 17 · 1 | 13 (49 of 71) |
| G9 | 16 | 1 | 18 | 1 | 0 · 1 · 0 | 36 (13 of 19) |
| G10 | 18 | 0 | 18 | 0 | — | 1 (6 of 18) |
| G11 | 16 | 0 | 16 | 0 | — | 1 (2 of 16) |
| G12 | 17 | 0 | 19 | 0 | — | 12 (12 of 19) |
| G13 | 22 | 0 | 22 | 0 | — | 14 (6 of 22) |

**How far to trust it.**

- Twenty rows named a gate but could not be read; `--unreadable` lists them. At least three are failures (one each at
  G3, G8 and G9, the last two naming a High), so the fail counts are a lower bound.
- "C/H" includes Blocker and Major. A severity counts only when the row names it.
- Minutes run from the previous row, so they hold the stage's work and any wait nobody logged. Gates in one row share the
  same time. Many rows were written together and have no usable time: the G10, G11 and G13 medians rest on 2 to 6 rows.
- A gate that never failed may still have prevented something: an agent fixes a red build before it writes the row.

## Decision per gate

| gate | decision | why |
|---|---|---|
| G1 | keep | It records the user's agreement, so it has nothing to fail |
| G2, G3 | keep, merge the ids later | 12 of the 14 cycles that ran a design review failed it at least once, before any code existed. 55 of 64 entries name both ids |
| G4 | keep | The minutes are the writing of the tests. It never failed because a Red run is the expected result |
| G5, G6, G7, G7b | keep, one run and one row | 31 of 52 G5 and G6 rows name both. Separate ids still matter when only one is `n/a` or `checklist` |
| G8 | keep | Failed in 21 of 29 cycles; 20 of the 38 failures name a Critical or High |
| G9 | keep, measure again | The longest median and few recorded failures, but the unreadable one named two Highs that every earlier gate had passed. The route plan can already skip it |
| G10, G11 | merge later | No recorded failure in 18 and 16 cycles, and usually written in the same minute as the row before |
| G12 | keep | No recorded failure, but it is the last check before a merge that is hard to take back |
| G13 | keep the step | It is cleanup after the merge, not a check |

No gate is removed. The two that catch most, G3 and G8, are the ones that repeat: 33 and 38 failed rounds. A third of
the G3 failures and almost half of those at G8 name only Medium or Low findings, which is what 0.3.44 changed
(`docs/convergence.md`); newer logs will show whether that worked. The gates with no failures mostly hold the stage's real
work (G4 to G7b) or take little time (G10, G11), so dropping them would save little. The two merges rename ids that
state files, hooks and older logs use, so they belong in one change to the state format, not in a trim.

## By size tier

On 2026-12-29 `gate_stats.py` read every gate log (`*.log.md`, `*gate-log*.md`) under the same maintainer's home folder:
the projects' state folders, loose cycle and lane folders, an archive and a backup, dependency folders left out. 48 logs
had rows (4 copies dropped). `--by size` gives S 0, M 14, L 19, unknown 15, and `--by risk` gives a named risk 14, none 6,
unknown 28. These logs cannot say whether Tier S review pays for itself.

## State fields

`scripts/validate.py` already fails on a documented field that no skill or command mentions, so no field is unread in
the text. In practice many are never written. The sample is every JSON file with `gates` and `stage` under the
projects' `.claude/ship-cycle/` folders and one lane folder, counted once per branch and goal: 43 cycles. These fields
existed in the kit before the cycles ran and were still empty in all of them, or in all but one:

| field | cycles with a value | in the kit since | candidate |
|---|---|---|---|
| `bakeOff` | 0 | 0.2.30 | keep (maintainer's decision): nothing told the user it existed, so since 0.3.51 the design stage offers it. Count again later |
| `sizeEvidence` | 0 | 0.3.0 | keep for now: the `skip-root-cause` eval reads it. Else the evidence cell of the G1 row would do |
| `visualCheck` | 0 | 0.3.14 | keep: at least one UI cycle recorded it in the log only, so the rule to write it is what fails |
| `debug` | 0 | 0.3.20 | move to the gate log |
| `waveBarriers`, `waveReviews` | 1 | 0.3.19 | merge into one field |
| `releaseSmoke` | 1 | 0.3.6 | keep: needed only for release builds |
| `reviewJobs` | 1 | before 0.3.0 | keep: guards work running outside the session |

Fields added in 0.3.26 or later are left out, because the files are too old to judge them. The most common keys the kit
does not document are `pr` (16 cycles), `overlay` (11) and `worktree` (11, beside the documented `worktreePath`).
