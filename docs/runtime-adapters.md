# Runtime adapters — the same lifecycle on Claude Code and Codex

Contents: Roles and independence · Config and state: one convention, two locations · Session-start hook ·
Guard hook · Known gaps (0.3.0) · Keeping the two distributions honest · Prompt triage hook · Code-host adapter

The lifecycle is host-neutral: gates, tiers, the bright line, the engineering constitution and every stage
skill say the same thing wherever they run. Four things are not neutral — where bundled files live, how a
subagent is spawned, where config and state go, and how the user invokes it.

This file is the intended single home for that difference. §Known gaps lists the sites still hardcoded to one
host; `scripts/validate.py` does **not** check this, so reviewers do.

| concern | Claude Code | Codex |
|---|---|---|
| plugin manifest | `.claude-plugin/plugin.json` | `.codex-plugin/plugin.json` |
| bundled-file root | `${CLAUDE_PLUGIN_ROOT}` | the plugin's install directory, resolved by the host |
| project root | `${CLAUDE_PROJECT_DIR}` | the workspace root |
| spawning a role | the `Task` tool with an agent type | a native subagent |
| invocation | `/ship-cycle-devkit:ship-cycle …`, plus `/status`, `/resume`, `/ship` | the `sc-start` (any change) or `ship-cycle` skill by name; the three observability commands are **not shipped to Codex** (see §Known gaps) |
| overlay config | `.claude/ship-cycle.config.json` | `.codex/ship-cycle.config.json` *(intent — see §Known gaps)* |
| heavy-job lock | `flock` / `mkdir` on `env.heavyLock` (see `heavy-work.md`) | same; use a workspace or `$TMPDIR` path if `/tmp` is sandboxed |
| cycle state | `.claude/ship-cycle/<branch-slug>.json` | `.codex/ship-cycle/<branch-slug>.json` *(intent — see §Known gaps)* |
| design-tool adapter (`visualCheck.designTool`) | an installed design skill hooked into UI stages (`visual-check.md`) | not wired: the plain fallbacks apply |
| session-start reminder (#86) | `hooks/hooks.json` → `SessionStart` (`startup\|clear\|compact`) runs `hooks/session-start.cjs` | `hooks/codex-hooks.json`, same script with `--host codex`; runs once the user trusts it |
| prompt triage (#107, opt-in) | `hooks/hooks.json` → `UserPromptSubmit` runs `hooks/prompt-triage.cjs`, `SessionStart` runs it with `--session`; silent unless `SHIP_CYCLE_AUTOSTART=on` | `hooks/codex-hooks.json`, with `--host codex`; same opt-in |
| host transcript (read by `sc-retro`) | search `~/.claude/projects/*/<session-id>.jsonl` (the cwd slug can change on a directory rename), subagents in `<session-id>/subagents/` | `~/.codex/sessions/<YYYY>/<MM>/<DD>/rollout-<time>-<id>.jsonl` (under `$CODEX_HOME` if set) |

Everything in the skills that reads `${CLAUDE_PLUGIN_ROOT}/docs/…` means "this kit's own `docs/`
directory"; on Codex, resolve it against the plugin's install directory. Nothing in the lifecycle depends
on the literal variable.

## Roles and independence

The stage skills name roles — architect, critic, security-reviewer, executor, judge lens. A role is **a
separate agent that did not author the thing it is looking at**; which agent type provides it is a host
detail. On Claude Code that is a `Task` spawn, using a specialized type where the environment has one and a
`general-purpose` agent briefed with the role's prompt where it does not. On Codex it is a native subagent,
selected from the active role/model catalog.

Two properties survive the translation or the kit is not running:

- **Reviewer ≠ author** (§core 1). A host that cannot give you a second agent cannot run sc-design's critic,
  sc-review's lenses or sc-qa; it can run everything else.
- **The model and effort are passed explicitly** (§core 6), resolved once at PREFLIGHT into `state.models`
  and `state.effort`. Do not hard-code model identifiers in the overlay or the skills: `modelRouting.tierMap`
  maps tiers to whatever the host's current catalog calls them, which is why it is a per-project setting and
  not a constant in this repo.
- **On Codex without a `tierMap`, propose the parent's own model and effort for every stage at G1**, and lower a stage
  only with a reason. OpenAI's subagent guide says to "start with the same model and reasoning effort for its subagents"
  on its top models (https://learn.chatgpt.com/docs/agent-configuration/subagents, read 2026-12-29).
- **Two-pass agents without live messaging.** Where a rule runs one agent through two passes in sequence
  (the wave check's cold pass, then spec alignment — §`${CLAUDE_PLUGIN_ROOT}/docs/wave-check.md`; the G8
  cold lens's blind pass (or `combined`'s review), then the review-focus compare — §`${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md`)
  and the host cannot send a running agent a second message — Codex subagents among them — run two agents
  on the same pinned model and pass the first one's frozen output to the second.

## Config and state: one convention, two locations

The **file format, the state shape, the slug rule, the gate values and every semantic are identical**. Only
the parent directory differs, and it follows the host you are running under: Codex reads and writes
`.codex/`, Claude Code reads and writes `.claude/`.

**Precedence when both exist** *(intent — §Known gaps)*. Read the directory for the host you are running
under. If it has no overlay
config and the other does, **read the other's config** — overlay config is project policy, it is
host-neutral, and duplicating it is exactly the "duplicate business-specific overlays" the kit avoids. Log
which file was used, so a surprising route is traceable.

**Cycle state never crosses** *(intent — §Known gaps)*. `.claude/ship-cycle/` and `.codex/ship-cycle/` are separate, and a cycle
started under one host is resumed under that host. State points at worktrees, review jobs and artifact paths
created by a specific runtime; adopting another host's half-finished cycle would mean inheriting handles it
cannot use. A cycle interrupted on one host and resumed on the other starts a fresh cycle for that branch.

Add **both** `.claude/ship-cycle/` and `.codex/ship-cycle/` to `.gitignore`; the overlay config files are
committed.

## Session-start hook

A long cycle crosses a compaction or a `/clear`, and the state-file discipline
(§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md`) breaks silently there: the new context does not know a cycle
is mid-flight. The hook restates the facts so the session reads the state file instead of guessing.

**What it does.** On `SessionStart` with source `startup`, `clear` or `compact`, `hooks/session-start.cjs` finds the
repo of the session's working directory (the `cwd` in the hook's stdin JSON, else its own), reads the branch from the
HEAD file, derives the slug (§`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — The slug) and reads
`.claude/ship-cycle/<slug>.json`. When the stage is mid-pipeline or `parked`, it prints three lines:

```text
ship-cycle: active cycle on branch `feat/x` - stage sc-review, next gate G8, loops G8=1/3.
State: .claude/ship-cycle/feat-x.json (gate log beside it).
Run /ship-cycle-devkit:resume's reconcile before acting.
```

A parked file says `parked cycle … since <date> - resume stage <s>` and that the park reason is in the file. The next
gate is the first gate of the stage not yet recorded; the script mirrors the pipeline table in
`${CLAUDE_PLUGIN_ROOT}/skills/ship-cycle/SKILL.md`, and `scripts/validate.py` compares the two.

**After a compaction it also names the kit version it runs from (#198)**, with or without a cycle, because the host brings
back skill bodies loaded earlier and those may come from an older version whose `docs/` folder is gone.

**Silent** in every other case, and on any error: it always exits 0. It is built not to stall a session start (only
small regular files are opened, no network path is followed, no process is started) and not to pass on free text: the
state file and the branch name can be written by anyone with repo access, so only whitelisted values are printed, never
`goal`, `parked.reason` or a gate's `n/a` reason. The script's header holds the exact limits.

**Runtime: Node.** One dependency-free CommonJS file, about 30 ms, the same on Linux, macOS and Windows. A Claude Code
install without `node` on PATH gets a non-blocking "hook error" line at session start.

**Opt-out.** Set `SHIP_CYCLE_HOOK=off` (also `0`, `false`, `no`, `disabled`) in the environment or in the
`env` block of `.claude/settings.json` / `~/.claude/settings.json`; the script then exits silently. That
switch is read by the script, so it **cannot** silence the spawn error when `node` itself is missing —
there, `"disableAllHooks": true` in settings (every hook, this one included) or disabling the plugin is
the way out.

**Registration.** `hooks/hooks.json` sits at the plugin root and the Claude manifest does not name it; the validator refuses
a `hooks` key there, so there is one registration path.

**Codex (#206, tested on Codex CLI 0.179.0).** Its manifest names `hooks/codex-hooks.json`: the same session and prompt
hooks with `--host codex`, so they read `.codex/ship-cycle/<slug>.json`, or the `.claude/` one when that file does not
exist (the skills still write there on Codex). Without that entry Codex falls back to `hooks/hooks.json`
and runs the scripts in Claude mode. Codex skips a plugin's hooks until the user has trusted them. It sends the same
`cwd` and `source` fields on stdin, and the plain text reaches the model as a developer message.

## Guard hook

**What it does (#203).** With `SHIP_CYCLE_GUARD=on` (environment or a settings `env` block), `hooks/guard.cjs` denies a
tool call that breaks one of four rules, and only while a non-terminal cycle exists in this checkout or a linked
worktree: a commit on a protected or maintained branch; an agent spawned without `model` on the cycle's branch; a git
command that moves the branch or tree while `gitFreeze` is active (`git worktree` add, remove, move and prune: any
cycle's freeze, but a snapshot freeze allows its own `add --detach`); `git stash` in a linked worktree. The denial names the
rule and the way forward. Judgment rules (scope, triage, test-first) stay prose.

It is a guardrail, not a boundary: it reads the command text, so a script, an alias or `bash -c` passes, and whatever it
cannot read it lets through. The spawn rule sees only the cycle of the branch the session itself is on, and the
PowerShell tool is not checked. It may also stop a call that was fine; then turn it off for that session or adjust
`vcs.protectedBranches`. It is registered for every plugin user, so node starts on each Bash or agent call (10–30 ms)
even when it is off. Claude Code only: Codex's tool-call hooks were not tested.

## Known gaps (0.3.0)

Stated rather than implied, because the table above describes the intended convention and the kit does not
yet execute all of it:

- **The observability commands are Claude-only.** `commands/{status,resume,ship}.md` are declared by the
  Claude manifest, not the Codex one, and implement themselves with Claude's inline `!`-bash reading a
  hardcoded `.claude/ship-cycle/<slug>.json`. Codex gets the stage skills; it does not get `/status`,
  `/resume` or `/ship`.
- **Config and state resolve to `.claude/` in the skills.** PREFLIGHT Stage 0.3 reads the plugin's
  `projectConfig` setting, which only the Claude manifest declares, and about a dozen sites across the
  skills, the commands and the state-shape doc name `.claude/ship-cycle/` directly. The `.codex/` rows in
  the table and the precedence rule above are **design intent, not yet implemented** (only the Codex hooks read
  `.codex/` state, with the `.claude/` fallback) — and that rule
  currently disagrees with Stage 0.3, which says an absent config falls back to built-in heuristics rather
  than to the other host's file. Stage 0.3 is what executes today.
- **The three commands** are not offered on Codex: a 0.179.0 session listed the plugin's skills and no command.
- Closing these means resolving the host directory once in PREFLIGHT and naming it `<host-dir>/ship-cycle/`
  everywhere else. That is the remainder of #47's deliverables (3) and (4).

## Keeping the two distributions honest

`scripts/validate.py` checks that both manifests parse and carry their required fields, that their versions match each
other and the newest CHANGELOG heading, and that both point at the same skills directory. It does not check that the
*lifecycle* means the same on both hosts: a change that adds a host-specific rule to a stage skill is for review to catch.

## Prompt triage hook

**What it does.** With `SHIP_CYCLE_AUTOSTART=on` (also `1`, `true`, `yes`, `enabled`) in the environment
or a settings `env` block, `hooks/prompt-triage.cjs` asks for entry triage (§sc-start — Entry triage) in two
steps (#164):

- **`SessionStart` (`startup`, `clear`, `compact`), run with `--session`:** the full instruction, once — classify
  the request (code change → `sc-start`, which picks the mode; design-only → design-only route, one stage's job → that skill standalone,
  question/status check/approval/research/writing → no cycle and no triage line). It comes back after a
  compaction, which may have dropped it.
- **`UserPromptSubmit`:** a short reminder on each prompt. It works alone too, for a session that was resumed or
  that got the flag after its start.

Unset or any other value: silent. It is opt-in because it adds text to every prompt; the hook itself is
registered for every plugin user, so node starts on each prompt (about 50–100 ms) even when it stays silent.

**When the reminder is silent.** When a non-terminal state file exists for the current branch (a `parked` cycle does not
silence it: the model must still ask "resume or replace?"), and on turns the user did not type: a task notification or
an agent's message, with only the host's own fixed text around it. `scripts/prompt_hook_test.py` holds those shapes as
recorded from real sessions. A prompt that pastes such a message and adds anything is still triaged.

**Cycles in other worktrees.** A non-terminal cycle in another checkout of the same repo does not silence the
reminder, because a new request in this checkout still needs triage; it adds one sentence saying that a message
about that work is a follow-up. An epic between two PRs has no cycle state file and is not detected.

**Contract.** Exit 0 on every path, bounded reads, no network, no child process. The output is a fixed ASCII string, so
nothing from the prompt or the repo reaches the model through it; `--host codex` prints it as plain text.
`scripts/prompt_hook_test.py` checks it.

## Code-host adapter

PREFLIGHT resolves which adapter gives the kit its code-host capabilities (open a PR, poll mergeable, merge,
read the merge back, create/list issues) and records `state.env.host` on either host: overlay
`vcs.hostAdapter`, else a host CLI on PATH (`gh`, `glab`) with its auth check, else a connected MCP server
exposing PR tools, else `manual`. A Codex sandbox often has no CLI or credential, so expect `manual` there:
the kit prints the PR/issue body for the user to open by hand. `rest` (token from `git credential fill`) is
an opt-in the user consents to at G1;
`${CLAUDE_PLUGIN_ROOT}/scripts/code-host.cjs` implements it for GitHub.com and runs only when the state records that adapter. Its
`pr-merge` needs the reviewed head's full sha, so a head that moved is refused, and it reads the merge back.
Exit 4 means a write was sent and its outcome is unknown: read the PR or the issue list before you retry.
It does not list PRs, or comment on or close issues; hand those steps to the user.
