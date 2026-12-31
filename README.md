# Ship-Cycle DevKit

A portable [Claude Code](https://code.claude.com) plugin that drives a single goal through a
**gated development lifecycle** — requirements → design → review → test → implement → verify → PR —
enforcing an engineering constitution at each gate, with **risk-based model routing** for token
efficiency.

It is **framework-agnostic**: everything project-specific (monorepo paths, test commands, VCS repo,
i18n layout) lives in a small per-project overlay config. The plugin has **no external dependency** —
it runs on stock Claude Code with the `Task` tool, and opportunistically uses specialized subagent
types if your environment provides them.

## What's inside

Composable skills — a thin orchestrator that chains one short skill per stage (each usable à la carte):

| Component | Path | Purpose |
|---|---|---|
| `sc-start` (entry) | `skills/sc-start/` | Triage of a request, its mode by risk (Simple, Standard, Advanced), and the whole Simple path |
| `ship-cycle` (orchestrator) | `skills/ship-cycle/` | PREFLIGHT + worktree + routing + state + gate chaining + model routing + state-file handoff between stages |
| `sc-brainstorm` | `skills/sc-brainstorm/` | Discovery: clarify a vague goal, propose a design, get acceptance |
| `sc-design` | `skills/sc-design/` | Architect design + adversarial critic review |
| `sc-tdd` | `skills/sc-tdd/` | Write failing tests first (Red) — the default for logic changes |
| `sc-implement` | `skills/sc-implement/` | Green + build, in git worktree isolation (parallel stacks) |
| `sc-review` | `skills/sc-review/` | Independent review sized by risk: one combined reviewer, added lenses, or the full set with a spec-blind cold lens |
| `sc-qa` | `skills/sc-qa/` | Integration/E2E + front↔back seam contracts |
| `sc-ship` | `skills/sc-ship/` | Docs + evidence verify + PR + branch/worktree cleanup |
| `sc-coordinate` (à la carte) | `skills/sc-coordinate/` | Short skill for a session that only coordinates one Standard or Advanced change, several, or an epic: spawn, relay, merge, watch for stalls |
| `sc-audit` (à la carte) | `skills/sc-audit/` | Cross-surface parity audit: gap matrix + risks + cutover/ship verdict (not in the default chain) |
| `sc-retro` (à la carte) | `skills/sc-retro/` | Post-cycle diagnosis from log + transcript: cited kit friction, redacted issue drafts filed only on approval (never a gate) |
| Engineering constitution | `docs/engineering-constitution.md` | The rules the gates enforce (SOLID/OWASP/DDD/TDD/…) |
| Skill parts | `docs/{external-review,manual-gate,release-checklist,coverage,boot-smoke,waved-execution,mobile-qa,qa-reuse,sibling-guards,required-sources,epic-coordination,work-planning,owner-decisions,route-changes}.md` | Conditional sections of the skills, read only when they apply; `scripts/validate.py` checks them in place and holds each `SKILL.md`, and all instruction text together, to a size budget |
| Reference docs | `docs/{review-routing,model-routing,state-file,state-resume,gate-log,test-baseline,worktree-recovery,bake-off,visual-check,impl-status,wave-check,red-gate,unverifiable-from-diff,cycle-ownership,review-only,pr-sets,convergence}.md` | Detail the skills point to instead of carrying every cycle |
| Runtime adapters | `docs/runtime-adapters.md` | The whole of the Claude/Codex difference: paths, spawning, config/state locations, invocation |
| Structural self-check | `scripts/validate.py` + `scripts/validate_selftest.py` | Cross-references, state producers/consumers, gate coverage, manifest and version parity — run in CI on both OSes |
| Gate statistics | `scripts/gate_stats.py` + `evals/gate-cost.md` | Per-gate passes, failures and time from archived gate logs, and the keep/merge decision drawn from them |
| Behaviour evals | `evals/` | Pressure scenarios per load-bearing rule + deterministic post-checks on transcript/state/git; checkers tested on fixtures in CI, live RED/GREEN runs manual (never a required check) |
| Review comparison | `evals/review_compare.py` | Seeded-defect tasks: defects found, false findings, tokens and time per review setup; live runs manual |
| Impl prompt templates | `prompts/impl-{backend,web,mobile}.md` | Stack-specific implementation prompts (adapt to your stack) |
| Overlay config + schema | `docs/ship-cycle.config.{example,schema}.json` | The per-project config and its JSON Schema |
| Observability commands | `commands/` | User-invokable `/status` · `/resume` · `/ship` slash commands (read-only by default) |
| Prompt triage (opt-in) | `hooks/` | `SessionStart` + `UserPromptSubmit` hook: with `SHIP_CYCLE_AUTOSTART=on` (or `coordinate`), asks for a one-line entry triage (mode, standalone skill or no cycle, and why) — full text once per session, a short reminder per typed prompt; silent otherwise (node still starts per prompt) |
| Session-start reminder | `hooks/` | Optional `SessionStart` hook: after startup/`/clear`/compaction, states an active or parked cycle on this branch in three quiet lines, and after a compaction names the kit version it runs from (silent otherwise; `SHIP_CYCLE_HOOK=off` disables) |
| Guard (opt-in) | `hooks/` | `PreToolUse` hook: with `SHIP_CYCLE_GUARD=on` and a cycle running, denies a commit on a protected branch, an agent without an explicit `model`, git moves during a freeze, and `git stash` in a linked worktree (reads command text; spawn rule sees only the session's branch; no PowerShell) |

## What is mandatory

Any change that ends in a commit for review goes through `sc-start` — it says the mode in one
`triage:` line before acting, and you can override it. That includes edits handed to a subagent and work
already started outside a cycle (stopped and restarted, or adopted with a `post-hoc` G4 row). Small is
cheap, not exempt: a change without risk runs in Simple mode, and in a cycle Tier S and the route plan
(confirmed at G1) drop the stages a change does not need.
`SHIP_CYCLE_AUTOSTART=on` makes the plugin's hook add that triage instruction at session start, with a short reminder per prompt
(`coordinate`: see [Modes](#modes));
unset, triage runs only when the skill is consulted.
Work planning groups several requests before PREFLIGHT, with a reason per group; parallelize only to save time.

## Modes

`sc-start` picks the mode by risk first, then size. When in doubt it is Standard, and a mode only goes up.

| mode | when | what runs |
|---|---|---|
| **Simple** | no risk tag, one module, no new or changed interface, no open design choice, no epic item, nothing that blocks today removed or loosened, no visible UI change beyond the wording of existing text, no datastore outside the run's own throwaway one, and no overlay rule that needs the full cycle (the list is in `skills/sc-start/SKILL.md`) | `sc-start` alone: agreed criteria, test first, tests and build, coverage where declared, one independent reviewer (plus the lenses the nature lists in `reviews`), PR; merge only on your go |
| **Standard** | anything else | the `ship-cycle` lifecycle |
| **Advanced** | a full-set risk tag, or too wide for one module | the `ship-cycle` lifecycle with the full reviewer set |

**Nothing mechanical enforces the Simple path.** It writes no state file and no gate log, only a note,
`.claude/ship-cycle/<branch-slug>.simple.md`. `/status` lists that note (and prints the current branch's) but shows no stage or gate for
it, the session-start reminder and the prompt hook do not read it, and the opt-in guard is inactive unless
another cycle is running in the repository. The tests of this repository check that the rules are written, not that an
agent follows them. Simple has no design critic, no QA stage and no list of open sibling PRs. On a host without a
second agent it stops before the PR. A Simple change is not always a light one: the reviewers your overlay lists
for a nature still run.

What a session loads in each mode, in bytes of instruction text, checked by `scripts/validate.py` (documents read
only in some cases are not counted):

| session | loads | limit |
|---|---|---|
| Simple, main | `skills/sc-start/SKILL.md`, `docs/review-routing.md` | 16,200 |
| Simple, reviewer | `docs/review-checklists.md`, `docs/review-routing.md` | 17,000 |
| Standard, to G1 | `skills/sc-start/SKILL.md`, `skills/ship-cycle/SKILL.md`, `docs/state-file.md`, `docs/gate-log.md`, `docs/cycle-ownership.md`, `docs/review-routing.md`, `skills/sc-brainstorm/SKILL.md`, `docs/model-routing.md`, `docs/sibling-guards.md` | 137,000 |
| Coordinating, main | `skills/sc-start/SKILL.md`, `docs/review-routing.md`, `skills/sc-coordinate/SKILL.md`, `docs/epic-coordination.md`, `docs/cycle-ownership.md` | 31,500 |

### Coordinator start (opt-in)

With `SHIP_CYCLE_AUTOSTART=coordinate` the session's hook also sends Standard and Advanced work to `sc-coordinate`:
your session only spawns an orchestrator, relays your answers and merges. `on` and its synonyms behave as before, and
on Codex `coordinate` behaves as `on`. It does not apply when you ask for `ship-cycle`, want to settle looks on the
running app, or a change moved up from Simple, and a direct cycle already in flight stays direct.

Know before you turn it on:
- it costs one more agent and at least one relay per Standard change;
- the relay of your G1 answer to the orchestrator **has not been proven in a live run**;
- some hosts may refuse a relayed answer as your approval. The orchestrator then stops, and you continue the cycle
  with `/resume` in your own session, run from the cycle's directory (its worktree, if it has one).

## Install

```bash
# add this repo as a marketplace, then install
claude plugin marketplace add leee1124/ship-cycle-devkit
claude plugin install ship-cycle-devkit

# team-shared (recorded in the project's .claude/settings.json):
claude plugin install ship-cycle-devkit --scope project
```

### Codex

The repo ships `.codex-plugin/plugin.json` alongside `.claude-plugin/plugin.json`, so the **stage skills**
(`ship-cycle` and the `sc-*` set, `sc-start` included) install and run on Codex — invoke a skill by name rather
than with Claude's slash-command syntax. The lifecycle, the gates and the engineering constitution are
shared; every host-specific difference is listed in one place, `docs/runtime-adapters.md`. Claude Code
installation and commands are unchanged.

**Not yet on Codex in 0.3.0**, and deliberately not papered over:

- **The observability commands** (`/status`, `/resume`, `/ship`) are Claude-Code-only. They live in
  `commands/`, which Codex does not load, and they are implemented with Claude's inline
  `!`-bash against a hardcoded `.claude/` path.
- **Config and state still resolve to `.claude/`** everywhere in the skills. `docs/runtime-adapters.md`
  describes the intended `.codex/` convention and its precedence rule; that is design intent, not yet
  implemented (the hooks already read `.codex/` state, else `.claude/`).
- **Hooks** run on Codex only after you trust them; until then Codex skips them.
- Installing from a local marketplace, loading the skills and running the hooks were tested on Codex CLI 0.179.0; a full
  cycle was not.

Local development / trial without installing:

```bash
claude --plugin-dir /path/to/ship-cycle-devkit
claude plugin validate /path/to/ship-cycle-devkit
```

## Use

Ask for a change in your own words ("fix this", "add X", "ship it"): `sc-start` triages it and picks the mode.
To run the full lifecycle on a goal, type:

```
/ship-cycle-devkit:ship-cycle  add rate limiting to the login endpoint
```

### Observability commands

User-invokable slash commands for inspecting or steering an in-flight run (read the cycle's state file at
`.claude/ship-cycle/<branch-slug>.json`, keyed by the current branch — run them from the cycle's own
working directory; they resolve the branch with `git branch --show-current`, which needs **git ≥ 2.22**):

- `/ship-cycle-devkit:status` — print the current stage, gate table (G1–G13), loop counts, **size tier**,
  resolved model **and effort** routing, the **cost so far**, in-flight **review jobs** and any **git-write
  freeze**, **parked** cycles, the worktree, and the last rows of the append-only **gate log**
  (`.claude/ship-cycle/<branch-slug>.log.md`, archived at G13 and summarized in the PR body). Read-only.
- `/ship-cycle-devkit:resume` — resume an interrupted or `parked` run: reconcile the worktree with the
  state file first, then continue from the stage it picks (doesn't restart completed stages).
- `/ship-cycle-devkit:ship` — jump to the ship stage when the required upstream gates (G1–G9) are green;
  refuses if any gate is unmet.

### Session-start reminder

Long cycles cross a compaction or a `/clear`, and the new context does not know a cycle is mid-flight. The
plugin's `SessionStart` hook (`hooks/hooks.json`, matcher `startup|clear|compact`) reads this branch's state
file and, if the stage is mid-pipeline or `parked`, adds three lines of context (after a compaction also one line with
the kit version it runs from, with or without a cycle):

```text
ship-cycle: active cycle on branch `feat/x` - stage sc-review, next gate G8, loops G8=1/3.
State: .claude/ship-cycle/feat-x.json (gate log beside it).
Run /ship-cycle-devkit:resume's reconcile before acting.
```

It is read-only, starts no process (the branch comes from the HEAD file), reads only small regular files,
prints only whitelisted values — never the state's free text, and the branch only if it is plain
`[A-Za-z0-9._/-]` — and exits 0 silently on anything unexpected. It needs `node` on PATH. Disable it with
`SHIP_CYCLE_HOOK=off` in your environment or a settings `env` block; if `node` is missing, that switch
cannot silence the spawn error — use `"disableAllHooks": true` or disable the plugin. Details, the Node
choice and the Codex gap: `docs/runtime-adapters.md` §Session-start hook.

## Project overlay (make it yours)

Copy the example into your repo and edit it — this is the only project-specific file:

```bash
cp docs/ship-cycle.config.example.json <your-repo>/.claude/ship-cycle.config.json
```

It supplies:
- **`vcs`** — provider, `repo`, `defaultBase`, protected branches, `maintainedBranches` (other long-lived branches that may need the same fix), optional issue tracker/board.
- **`changeNature`** — path globs → nature, with the `tests`/`build` commands and `reviews` lenses to
  run. This is what routes a `.java` change to JUnit, a `.tsx` change to Playwright + a designer review,
  etc. Size and risk already pick the reviewers, so name a lens here only if that nature needs
  it on every change.
- **`i18n`** — optional path to an i18n-parity config (the i18n hook ships separately).
- **`audit`** — optional inputs for the à-la-carte `sc-audit` skill: the `sourceOfTruth` contract, the
  consumer `surfaces` checked against it, domain `modules`, and `reportDir`. Omit to derive from `changeNature`.
- **`externalReviewers`** — optional out-of-process review agents (a different model or CLI entirely). A
  `changeNature[].reviews` entry of the form **`external:<name>`** adds one as an **async review job**:
  freeze → snapshot → release → launch → poll → judge on completion, with the cycle free to suspend and
  resume in between. You supply the commands; the kit never hard-codes a vendor. The `external:` prefix is
  what keeps a foreign reviewer an *additional* lens rather than a replacement — it can never occupy a
  built-in lens's slot, so one named `cold` cannot silently retire the in-session cold lens.
- **`modelRouting`** — optional overrides of the base pyramid / risk-gated upgrades.
- **`env`** — optional per-cycle cost knobs for continuous runs: reuse a running dev server, share
  `node_modules` across worktrees, reuse one e2e install. Opt-in; correctness always wins (boots clean
  when a change needs isolation). Sharing `node_modules` links each worktree into one store, so teardown
  **sweeps for links and unlinks before it deletes** (sc-ship G13) — a delete that resolves the link would
  destroy the shared install.

If the overlay is absent, ship-cycle falls back to built-in heuristics and logs that defaults are used.

> **Commands run from the repo root.** `changeNature[].tests`/`build` execute at the repository root, so use
> root-relative forms — `cd apps/api && ./gradlew test`, `npm run test -w apps/web`, `npx tsc --noEmit -p apps/mobile` —
> not a bare `./gradlew` that assumes a subdir cwd. Run the observability commands and stages from **the
> cycle's own working directory** (its worktree if one was created, else the main checkout): the per-branch
> state file lives there and is keyed from that cwd's current branch.
> **Gitignore the run state.** Add `.claude/ship-cycle/` (and `.codex/ship-cycle/` if you use Codex) to
> your `.gitignore` — it holds the
> per-cycle, per-branch run state, not meant to be committed (the overlay config
> `.claude/ship-cycle.config.json` *is*).

## Model routing (token efficiency)

Models are assigned by **cost-of-being-wrong × cost-of-verification**, not by role name:

- **Base pyramid**: *high* tier on design & security/quality review, *mid* on implementation/QA,
  *low* on docs/style/plumbing. (~30% cheaper than "everything on the top model" while keeping review
  quality.)
- **Risk-gated upgrade**: only high-risk changes (auth/payment, schema migration, public API contract,
  complex algorithm) bump the *single matching role* to the top tier — matched to the *kind* of risk,
  not always the same role.
- **Effort is priced on the judgment/mechanics axis, not on stage names.** The two most judgment-dense
  pieces of work answer to no stage's name — **root-cause analysis** and **triage** — so they sit at `high`
  on every change, while setup, discovery, commit/push/PR and running tests sit at `low`. Review effort
  **scales with the size tier** rather than being pinned at the top; the edit inherits the tier.
- **Bigger levers than tier choice**: prompt caching, the effort dial, and "cheap path first" for
  implementation.
- **Enforced, not just documented**: PREFLIGHT pre-resolves each stage's tier into a concrete model
  (`state.models`) and its effort into `state.effort`, and every stage passes both explicitly — a
  specialized agent type (`quality-reviewer`, …) otherwise silently overrides your tier with its own
  default (§core 6).
- **Measured, not just asserted**: every run ends with a **cost readout** — per-stage tier/model/effort plus
  whatever usage your host exposes, the run total, and which risk upgrades fired. So the efficiency claim
  above is checkable on *your* repo, and `tierMap`/`effortMap` are tunable with data instead of intuition.
  What the host doesn't expose is printed `unavailable`; nothing is estimated.

Tier names (top/high/mid/low) map onto whatever model lineup your environment offers, via `tierMap`;
effort levels (xhigh/high/medium/low) map through `effortMap` the same way.

## Right-sizing & pruning

Two rules that keep the kit from bloating — and from being trimmed into uselessness.

**Size before ceremony.** PREFLIGHT picks a **change-size tier (S/M/L)** up front and records it in state;
every later stage reads it. **Tier S** — a one-liner whose cause is already corroborated by ≥2 independent
code sites — takes no worktree, no verification fleet (bar one refuter on a surviving Critical/High) and the low
tiers (never for the review). **Tier M** is one module; **Tier L** is several modules or stacks, or a schema/data or permission-model
change. S and M get one `combined` reviewer (security, quality, performance, algorithm) plus the lenses the change's
risk tags add; Tier L, money and existing-contract changes get the full set
(`docs/review-routing.md`; measurements and their limits in `evals/baselines/review-setups.md`). The tier dials
*ceremony* (stage count, model tier and effort, agent count); it never dials an *outcome*. Re-tiering is
monotonic **upward**: a change that turns out bigger adds the
ceremony back, and never drops a stage it already owes. Root-cause analysis, finding triage and the pre-PR
conflict check are outcomes — they are the cheapest stages in the pipeline and the first a right-sizing
pass reaches for, and cutting them is how you ship a misdiagnosed request confidently.

**Route at G1.** The tier is a guess from the diff; the route plan is the decision. sc-brainstorm ends with
a compact table of which stages run, which are skipped and why, which lenses and QA form apply, and which
model and effort run each stage with the reason (a row below the stage's documented tier needs one); the
user confirms it with the acceptance criteria, and every stage reads it from state. It can skip a ceremony
stage the tier would run (design, QA, and test-first only for layout/copy/config) with a named reason,
never review or an outcome, and only grows afterwards — a size or risk rise re-opens every skip. When the
job is one stage's, it recommends that skill standalone instead.

**"Simplify" means delete what the model already knows — not reduce line count.** Two very different kinds
of rule accumulate in files like these, and a blunt prune deletes the wrong one:

| prunable | load-bearing |
|---|---|
| Restatements of Clean Code / SOLID, "don't swallow exceptions", "use parameterized queries", "prefer meaningful names" — a competent model applies these unprompted | Toolchain absolute paths that aren't on `PATH`, wrapper scripts, runner flags a symlink/junction layout requires, build-artifact rebuild steps, dual-build dependency drift, VCS footguns (`git -C`, never `cd`; stage explicit files, never `-A`; a teardown that follows a `node_modules` junction and wipes the shared store) |

Everything in the right-hand column exists because of an incident that actually happened, and none of it is
inferable from general engineering knowledge. In a framework-agnostic kit the split generalizes cleanly:
**generic principles are prunable; overlay- and environment-supplied facts are load-bearing.** The same
test applies to your own `CLAUDE.md`/`AGENTS.md`.

## Prior art & inspiration

The Claude Code lifecycle/skill space is well populated — see
[Superpowers](https://blog.marcnuri.com/superpowers-claude-code-skills-framework) (Jesse Vincent) and
[claude-code-workflows](https://github.com/shinpr/claude-code-workflows). This kit borrows two of
Superpowers' best patterns: a small set of **non-negotiable rules** — stated with their rationale rather
than as shouted absolutes, so they generalize instead of over-triggering — and a **discovery gate** (refuse
to code a vague goal).

Where it differs: a **change-nature routing overlay** (one config maps paths → test/review lenses) and
**risk-based model routing** — assigning model tiers by cost-of-being-wrong, with a token-cost rationale
baked into the skill. If you want a mature, batteries-included framework, use Superpowers; this is a
leaner, cost-aware, overlay-driven take.

## License

MIT — see [LICENSE](LICENSE).
