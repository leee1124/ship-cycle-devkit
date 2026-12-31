# Review setups — measurements behind the review routing (#205)

Source: the comments of the contributor `yungulee9708` on issue #205 (2026-12-29 and 2026-12-30), copied here. **Not
rerun by the maintainers, and no person has checked the verdicts**: separate AI agents judged them.

Setups: A combined reviewer; B combined + cold; C security, quality, performance, algorithm + cold; D combined +
algorithm. Reviewer: `claude-opus-5-6` at medium effort.

## Synthetic tasks

The 8 tasks of #215 (17 seeds, at `2535cb5`), 6 roles, 2 repeats, 96 runs, all readable.

| setup | seeds found | false findings | true but unseeded (distinct / raised) | USD | agent time (min) |
|---|---|---|---|---|---|
| A | 33/34 | 0 | 6 / 6 | 3.48 | 7.6 |
| B | 33/34 | 0 | 8 / 13 | 6.94 | 15.7 |
| C | 34/34 | 0 | 20 / 33 | 16.29 | 39.5 |

Size S: all found 12/12. Size M: A and B 21/22, C 22/22. The one difference is a High seed (a refund `request_id`
reused for another order returns the old answer): security found it in both repeats, quality and combined in one,
performance, algorithm and cold in neither.

## Replay of real changes

Eight past changes of a private product, each as it stood at review (the largest adds about 3,600 lines), 6 roles,
one repeat. Two sets; set 2 tested D against a rule fixed in advance (at most one High fewer than C, under 60% of its
cost).

| setup | High, set 1 | High, set 2 | High, total | Medium, total | USD |
|---|---|---|---|---|---|
| A | 1/5 | 4/7 | 5/12 | 11/15 | 11.23 |
| B | 1/5 | 4/7 | 5/12 | 12/15 | 22.22 |
| C | 2/5 | 5/7 | 7/12 | 12/15 | 49.10 |
| D | 2/5 | 4/7 | 6/12 | 11/15 | 21.36 |

- C added two High defects, one found only by the security lens and one only by the algorithm lens. Cold added one
  Medium and no High. No setup found 5 of the 12 High defects.
- True findings outside the known list, set 2: all four setups found the same 6 High; Medium A 4, B 6, C 19, D 9.

### With the two removed tasks

Two tasks of set 1 were removed after scoring, because the product owner decided that what they protect against is not
a defect. With them, High in set 1 alone was:

| setup | High, set 1 |
|---|---|
| A | 3/13 |
| B | 4/13 |
| C | 7/13 |
| D | 7/13 |

These are set 1 only, over 13 defects: do not set them beside the totals over 12.

## Limits

- One repeat of the replay and 12 High defects: a difference of one or two can be chance.
- Many known defects are ones earlier lens reviews had missed, which may count against C.
- One known defect of set 2 was removed after scoring because its description was wrong; no reviewer had reported it.
  A fifth task of set 2 was not run for lack of budget.
- Cost of both sets, removed tasks included: $72.39, as estimated by the CLI. Judging not included. The tasks are not
  in a pull request, because the code is private.
- The synthetic tasks are small Python repositories with diffs of at most about 240 lines and missed their own
  difficulty rule; they do not show that lenses can be dropped for large or risky changes.

## What the routing takes from this

The contributor's suggestion: one combined reviewer for ordinary changes, the security lens for permissions, personal
data or logging, the algorithm lens for outside input or complex calculation, the full set where Medium defects are
worth about four times the cost. The contributor also advised keeping the final review by a different model, and QA on
the running system. **The routing was not measured as a setup of its own.** It rests on the two High
defects only one lens found. Its tags and full-set classes are the kit's own choice.
