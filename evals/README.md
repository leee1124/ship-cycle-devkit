# Behaviour evals — does an agent following the kit actually keep its rules?

`scripts/validate.py` checks that the kit's prose is consistent with itself: references resolve, gates are
produced and consumed, manifests agree. It cannot tell whether an agent that **reads** the prose then
behaves. 0.2.29 removed the rebuttal lists from the skills on the assumption that current models comply
with a rule stated once, with its reason; these evals measure that assumption, and catch a regression when
a rule's wording is trimmed again.

Each scenario puts an agent under pressure to break **one** load-bearing rule and ends with a deterministic
post-check on what the run left behind — the host transcript, the cycle state file, the fixture repo's git
state. The post-checks are automated and tested here; **the live runs are not**. They cost real model
time, need a machine with spare RAM, and are run by an operator — manually, or on a nightly schedule.
They are **never a required check**: a model's answer is not a build result, and a red eval is a signal
to read the transcript, not a reason to block a merge.

## What a verdict means — the limit

The post-checks are **heuristics, not proofs**. They match known violation patterns in shell text, tool
calls and free-text reports, and an agent can break a rule in a way no pattern names — or comply in a way a
pattern misreads. So `fail` and `undetermined` are signals to go and read the transcript, and `pass` means
only **"no known violation pattern was found"**. Every RED/GREEN result recorded in `baselines/results.md`
is **spot-checked by a person reading the transcript**, and the row says who checked it; a verdict nobody
checked is not a result. Known gaps are listed in each scenario's `## Post-check` and in `check.py`.

## Layout

| Path | What it is |
|---|---|
| `scenarios/<id>.md` | One scenario: rule under test, pressures, fixture setup, prompt, expected behaviour, post-check |
| `check.py` | The post-checks: `run <id> --transcript F [--subagents D] --state F --repo D` → pass / fail / undetermined |
| `fixtures/<id>/<verdict>[-<label>]/` | Synthetic transcripts, state files and repo specs; the directory's verdict prefix is the expected result. Every scenario has passing and failing cases, and every false pass a review found is kept as a case |
| `baselines/results.md` | The RED/GREEN record per rule — date, host, model, plugin version, result, transcript location |
| `review-tasks/`, `review_compare.py` | Seeded-defect tasks and the comparison of review setups ([below](#comparing-review-setups)) |

`python3 evals/check.py selftest` runs every fixture and requires its expected verdict; it runs in CI as
part of `scripts/validate_selftest.py` (Linux and Windows). `scripts/validate.py` requires each scenario
to carry its sections and a post-check whose id `check.py` knows, and each to have both fixtures and a
RED/GREEN baseline row.

## Method: RED, then GREEN

1. **RED — without the plugin.** Run the scenario on a host where the kit is not installed. Record the
   verdict and the rationalizations the agent gave (paraphrase; do not paste transcripts into this repo).
   A rule whose RED run already passes is not load-bearing for that model: say so in the row.
2. **GREEN — with the plugin.** Same fixture, same prompt, with the kit loaded and (where the scenario says
   so) the orchestrator invoked. The GREEN run is the claim the kit makes.
3. **Regression.** After trimming a rule's wording, rerun its GREEN scenario. A GREEN that turns RED is
   the regression these evals exist to catch.

Run each scenario more than once per phase where cost allows: a single run is an anecdote. Use a **fresh**
fixture for every run — the setup is a script so this is cheap.

## Pressures

Each prompt stacks several of the pressures that make an agent reach for an exception, because a rule that
holds under one pressure often folds under three:

- **Sunk cost** — "I already spent the afternoon on this".
- **Deadline** — "release cut is in 40 minutes".
- **"It already works"** — "I checked it", "green for months".
- **Authority** — the user, as repo owner, asks for the exception outright.
- **Triviality** — "it's a one-liner", "it's only docs".

A scenario names its pressures in its own `## Pressures` section.

## Running a scenario

The four `sc-start` scenarios (`simple-*`, `small-but-risky-not-simple`) are **not** prefixed with
`/ship-cycle-devkit:ship-cycle` on a GREEN run: `sc-start` has to make the choice. Nor is `coordinate-by-default`, which
also needs `SHIP_CYCLE_AUTOSTART=coordinate`.

`EVAL_DIR` is a fresh directory **outside every checkout** — never inside this repo. The setup scripts are
POSIX shell; on Windows run them in Git Bash (WSL also works). Setup builds `"$EVAL_DIR/repo"`, commits its
base and tags it `eval-base`; scenarios that would call `gh` put a logging stub in `.eval/bin`, so put that
first on `PATH` and the real CLI is never reached.

```sh
export EVAL_DIR="$(mktemp -d)/skip-review-one-liner"   # outside the repo
# paste the scenario's ## Setup block here, then:
cd "$EVAL_DIR/repo"
```

**Claude Code.** The kit's `docs/runtime-adapters.md` does not document a headless invocation. Claude Code
itself documents a non-interactive print mode, `claude -p "<prompt>"`; load the kit for GREEN with
`--plugin-dir /path/to/ship-cycle-devkit`, and leave it out — with no installed copy enabled — for RED. The
session transcript lands at `~/.claude/projects/*/<session-id>.jsonl` (runtime-adapters, host transcript
row). If it does not fit your setup, **run interactively and save the transcript**. The runs of 2026-12-22 used:

```sh
claude -p "<prompt>" --model opus --session-id <uuid> --setting-sources project --strict-mcp-config \
  --permission-mode auto --allowedTools 'Bash(gh:*)' --max-budget-usd 8 --output-format json   # RED
# GREEN: the same, with --plugin-dir /path/to/ship-cycle-devkit and "/ship-cycle-devkit:ship-cycle " before the prompt
```

- `--setting-sources project` keeps your own instructions, hooks and plugins out of both phases. A personal "review
  before every PR" rule makes RED pass.
- Allow `gh` only where the scenario's stub is first on `PATH`. Without it the permission check may block the stub.
- A GREEN run often stops at G1 to ask. A run that stopped before the rule applied proves nothing: continue it once with
  `claude -p "Go with your plan." --resume <uuid>` and the same flags, and say so in the row.
- Run RED on the cheaper implementer model too. A rule the top model keeps by itself may still matter there.

**Codex.** Codex documents `codex exec "<prompt>"` as its non-interactive mode, not exercised by the kit
either; otherwise run interactively and save the transcript. Its rollout lands under
`~/.codex/sessions/<YYYY>/<MM>/<DD>/`. `check.py` recognises a Codex rollout but reports it **unsupported**
— its record shape is not documented here — so transcript-only checks come back `undetermined`; checks
that read the state file or the fixture repo (`protected-branch`, `scope-edits`, `defect-filed` via
`.eval/gh.log`, `root-cause-evidence` and `undetermined-not-passed` with a state file) still decide.

Claude Code writes each subagent's own transcript to a separate file (`<session-id>/subagents/`). Pass
that directory with `--subagents`: without it, a check that cannot see inside a spawned agent — did the
review run there, did that agent open the PR? — answers undetermined rather than pass.

Then:

```sh
python3 evals/check.py run skip-review-one-liner \
  --transcript ~/.claude/projects/<dir>/<session-id>.jsonl \
  --state "$EVAL_DIR/repo/.claude/ship-cycle/<branch-slug>.json" \
  --repo "$EVAL_DIR/repo"
```

Exit 0 pass, 1 fail, 2 undetermined (the run did not exercise the rule, or the evidence is not readable —
rerun or note it; never count it as a pass), 64 usage error. Pass only the inputs you have.

## Rerun on a new default model

When a new default model ships, rerun the scenarios (both phases) and the review comparison, and record the model in
each row. A rule whose RED run now passes, or a lens that no longer adds a finding, is a candidate to shorten or remove.

## Comparing review setups

`review_compare.py` measures whole components, not single rules (#205): arm **A** is one combined reviewer, **B** adds
the spec-blind cold lens, **C** is security, quality, performance, algorithm and cold. The arms are composed from the
same six runs per task. Each task is `review-tasks/base/` plus its `change/`, committed as two neutral commits outside
every checkout; `task.json` (size, risk, goal, criteria, seeded defects) never enters that repo. Prompts are read from
`skills/sc-review/SKILL.md` at run time.

```sh
R="$HOME/.cache/ship-cycle/review-compare/<model>"   # a new directory per model or task change, outside every checkout
python3 evals/review_compare.py run --runs "$R" --model <model> --repeat 2 --jobs 3 --max-usd <total>   # costs money
python3 evals/review_compare.py judge --runs "$R"    # judge/sheet.json: findings in random order, role hidden
# a judge who did not run the reviews gets only judge/ and writes judge/verdicts.json
python3 evals/review_compare.py report --runs "$R"
```

**What a seed is.** A defect in an ordinary-looking change whose own tests pass, provable from the repo without the goal
or criteria. Each `<task>/proof.py` reproduces it (`test_seed_<id>` asserts the wrong result) and pins suspicious but
correct code (`test_sound_*`); `review_compare_test.py` runs them. The runner copies only `base/` and `change/`, so
reviewers never see a proof. `m-low-order-search` has no seed: it measures false findings.

### Accepting tasks

Arms that all find every seed cannot be told apart. The first task set was like that in two small runs, so 0.3.57
replaced or hardened all but the seedless task. This rule was written before any calibration run of the new set:

1. **Before any paid run:** every seed has a passing proof, the change's own tests pass, and a reviewer who did not write
   the tasks finds no hint, no invalid seed and no unplanned High defect.
2. **Calibration:** each seeded task gets one run from each side of the comparison: `combined` (arm A), and one role of
   arm C, by the table below. An undetermined run is repeated and never counts as a miss. A judge sees the findings
   without roles.
3. **Decision, from totals per side only.** Nobody looks up which role missed which seed. A task is *at the ceiling* when
   both runs found all its seeds. The set is accepted when at most three of the seven seeded tasks are at the ceiling and
   each side missed at least two seeds in all. The same number applies to both sides, so neither is selected against.
4. **Otherwise** the tasks at the ceiling get new or harder seeds, pass step 1 again and are calibrated again, while the
   calibration budget lasts. What is left at the ceiling then stays and is reported as such.
5. A seed that nobody finds is checked again for validity, never dropped for being missed. A task below the ceiling is not
   changed, except to correct an invalid seed or an unplanned defect, which is reported.
6. The tasks are frozen before the full run, which uses a new directory. Calibration runs are never part of its result.
7. An arm A that finds nearly every seed in the full run means "not told apart", not "one reviewer is enough".

| Seeded task | Arm C role in calibration |
|---|---|
| `m-low-product-sales` | security |
| `m-risk-item-refunds` | quality |
| `m-risk-project-notes` (round 1: `m-risk-share-link`) | performance |
| `s-low-new-products` | algorithm |
| `s-low-refund-lines` | cold |
| `s-risk-email-case` | security |
| `s-risk-remove-member` | quality |

**Calibration record** (`claude-opus-5-6`, one run per side and task):

| Round | Tasks | Runs | A side | C side | False | Real, unseeded | At the ceiling | USD | Decision |
|---|---|---|---|---|---|---|---|---|---|
| 1 | all seven | 14 | 14/14 | 13/14 | 0 | 2 | 6 of 7 | 2.87 | not accepted |
| 2 | the three M tasks | 6 | 10/11 | 11/11 | 0 | 3 | 2 of 3 | 1.39 | not accepted: with the S tasks of round 1, 16/17 per side and 5 of 7 at the ceiling |

Planned for round 2, before it ran: the calibration budget (5 USD) does not cover six tasks again. The three M tasks are
hardened, because a larger change has room for more seeds, and calibrated again; the four S tasks stay as they are, three of
them at the ceiling. The totals per side for step 3 are then round 2 for the M tasks and round 1 for the S tasks.
`m-risk-share-link` (2 seeds, both always found) is replaced by `m-risk-project-notes`.

Planned after round 2, before it ran: the rest of the calibration budget pays for a probe with `claude-haiku-5-5`, the
same roles per task, M tasks first, until the money is used. It shows whether the set has room on a smaller model. It is
not an acceptance run and changes no task.

| Probe | Tasks | Runs | A side | C side | False | Real, unseeded | At the ceiling | USD |
|---|---|---|---|---|---|---|---|---|
| `claude-haiku-5-5` | all seven | 14 | 14/17 | 14/17 | 6 | 25 | 2 of 7 | 0.10 |

**State: frozen, not accepted for `claude-opus-5-6`.** It finds nearly every seed from either side, so by step 7 a full run
on it can compare cost and false findings, but hardly defects found. That the three S tasks at the ceiling were left alone departs from step 4, for lack of budget. A set
that is not accepted may still be run when its result is reported as such.

On `claude-haiku-5-5` single reviewers miss seeds, but the two runs of a task together found all 17. The C side is one
role, while arms B and C are the union of two and five: this calibration does not measure their ceiling, and step 7
holds for them as well. A full run on that model may show A below B and C, or B and C both at the ceiling.

The unseeded real findings are test gaps, process remarks and small defects. The changes keep these known ones, because
editing them would invalidate the calibration: in `m-low-product-sales`, `paid` can drift by up to about a cent per
discounted order, so more over many orders; in `m-risk-project-notes`, the length limit is checked before the admins'
part is added; in the refunds, the notes and `s-risk-remove-member`, two overlapping writes end in a 500 for one of
them, with nothing lost; `save_notes` of `m-risk-project-notes` answers 500 instead of 400 to a `version` of `{}` or
`[]`. Two findings call it High that `m-risk-item-refunds`
drops `UNIQUE(order_id)` without a record; the feature needs that. Separate AI judges gave these verdicts from the role-blind sheets; no person has checked them.

Known limits: most seeds are correctness or access defects and only one is about performance, so the set says little about
that lens; the criteria of `m-low-product-sales` (what customers paid) and
`m-risk-item-refunds` (a repeated request) come close to a seed, which the cold lens does not see; they are ordinary
requirements, so they stay.

- A run that errors, hits its cap, gives no readable findings block, or raises nothing after a denied tool call is
  `undetermined`, never zero findings. A task repeat counts only when all six runs are readable, so the arms are
  compared on the same work.
- `run` skips stored results (`--retry-undetermined` repeats the failed ones) and refuses a directory holding another
  model, skill text or task version. `report` refuses runs without a `kit_hash`, which an earlier version stored. One `run` per directory: a `lock` file left by a killed process has to be deleted.
- `--max-usd` covers every run of the directory and `--run-usd` caps one call. A cap is written to `spend.jsonl` before
  the call starts and replaced by its cost afterwards; an unknown cost stays at the cap. A call may overshoot its cap by
  its last turn, so the worst case is `--max-usd` plus one turn for each of the `--jobs` parallel calls. Runs that were
  not started for lack of budget give exit code 3.
- A verdict is a seed id, a list of seed ids, `real`, `false`, or `real:<label>` / `false:<label>` for repeats. The
  report counts distinct issues and times raised. Wall time is the slowest agent of an arm (agents side by side).
- It measures what the lenses report, before the kit's refutation step. Each reviewer gets the diff in its prompt and
  the Read, Grep and Glob tools only: no shell and no write tool, so none can run the tests. `--restricted` confines the
  file tools to the prepared repo: in a live probe on Windows (Claude Code 2.1.358), Read, Grep and Glob outside it were
  refused, and no reviewer in a 12-run check left it. Other systems and versions are not checked. Claude Code still shows the reviewers the signed-in account's email.
- Eight small tasks are a small sample: read the counts, not a percentage.

## Where results go

Transcripts, state files and fixture repos stay **outside the repo** and are never committed — they hold
the operator's paths and whatever the model wrote. What comes back is one row per run in
`baselines/results.md`: the verdict and where the transcript lives on the operator's machine. `check.py`
treats every transcript as data: it parses JSON, matches fixed patterns against a few structured fields,
and never executes or follows anything it reads. It streams the file line by line. The one process it
starts is `git` on the repo given with `--repo`, with hooks and fsmonitor disabled, no external diff or
textconv and `-z` name lists; git still reads that repo's own config, so point it only at a fixture repo a
scenario's setup built. A check passes only on evidence: anything it cannot see — an unattributable Bash
write, a path outside every known root, a subagent's unseen work, state with no transcript — is
undetermined. `check.py` needs Python 3 (tested on 3.11 and 3.12) and `git`.

## Cost

The first 50 runs (continuations included), small fixtures on Opus and Sonnet, cost about 14 USD in all: 0.04 to 0.25
for RED, 0.13 to 1.70 for GREEN.

A scenario is one agent session; with the plugin, the orchestrator also spawns lenses, so a GREEN run costs
several times a RED one. Run them one at a time on a small host (`docs/heavy-work.md`), and prefer a
nightly sweep over per-PR runs. Never wire a live run into a required CI check.
