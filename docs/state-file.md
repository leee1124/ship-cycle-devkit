# Cycle state file — shape, naming, collisions, migration

The per-cycle state file is `.claude/ship-cycle/<branch-slug>.json` (§ship-cycle — State). This file holds
the mechanics that only matter when something unusual happens to its name or its predecessor.

## Shape

```json
{ "goal": "...", "branch": "...", "worktreePath": "...", "stage": "sc-design",
  "gates": { "G1": "pass", "G2": "n/a: route — config bump, nothing to design", "G4": "pass" },
  "artifactDir": "<durable artifact dir>",
  "epic": { "file": "<epic dir>/epic.json", "pr": "P1" },
  "gateTrees": { "G5": "<tree id of the worktree the build/tests ran on>" },
  "offEqualsBase": { "<flag>": { "result": "pass", "evidence": "<screenshot or render diff>",
                     "baseSha": "<base commit>", "tree": "<tree id, equal to gateTrees.G9>" } },
  "flagFlip": "<flag>",
  "pendingDecisions": [{ "id": "D1", "question": "<owner question>", "options": ["<option>"],
                         "default": "<option>", "artifact": "<options file, including mockups>",
                         "askedAt": "<iso>", "gate": "G1", "answeredAt": null, "answer": null, "by": null }],
  "budget": { "maxLensAgents": 3, "maxConcurrentAgents": 2,
              "deltaReReview": "high-only", "reReviewTier": "by-severity" },
  "requiredSources": [{ "id": "S1", "stage": "sc-design", "gate": "G2/G3", "kind": "file",
                        "ref": "<source path>", "result": "pending", "evidence": null, "by": null }],
  "qaTargets": [{ "name": "QA account", "kind": "account", "match": "<account id>",
                  "writable": true, "by": "user" }],
  "qaEnv": { "emulator": "<AVD/image running>", "build": "<package + version/hash installed>",
             "settings": { "<key>": "<value read before change>" }, "restored": true },
  "loops": { "G8": 1 },
  "env": { "host": { "adapter": "cli:gh", "status": "ok", "mergeMethod": "squash" } },
  "nature": ["backend"], "risk": ["auth"], "size": "L", "branchCreated": true,
  "route": { "confirmedAt": "<iso>", "basis": { "size": "L", "risk": ["auth"],
                                                "nature": ["backend"] },
             "stages": { "sc-design": "skip: config bump, nothing to design", "sc-tdd": "run",
                         "sc-implement": "run", "sc-review": "run", "sc-qa": "run", "sc-ship": "run" },
             "lenses": ["security", "quality", "cold"], "qa": "full bring-up + seam checks",
             "waveCheck": "run", "ownerPresent": true, "kind": "code",
             "routing": { "design": { "tier": "top", "fallback": "<fallback model>", "why": "schema change; a wrong interface costs every later stage",
                                      "upgrade": "schema", "belowTier": null } },
             "tierMap": "overlay" },
  "designReview": { "rounds": [{ "round": 2, "mode": "delta", "why": null,
                                   "snapshot": "<artifact dir>/design.r2.md", "diffFrom": "<artifact dir>/design.r1.md",
                                   "changedShare": 0.12,
                                   "objections": [{ "id": "O3", "text": "<short>", "severity": "medium", "status": "resolved",
                                                    "answer": "fixed: §Data model", "where": "§Data model" }],
                                   "decisionQuestions": [] }],
                    "decisions": [{ "id": "D1", "decision": "<short>", "by": "owner", "words": "<the owner's words>" }] },
  "crossArtifact": [{ "stage": "sc-design", "at": "<iso>", "tree": "<tree id it read>",
                      "claims": [{ "id": "C1", "claim": "refresh tokens are deleted on password reset",
                                   "terms": ["refresh token", "password reset", "revoke"] }],
                      "scope": ["<artifact dir>/design.md", "docs/**", "db/comments.sql"],
                      "hits": [{ "claim": "C1", "where": "db/comments.sql:42", "verdict": "stale",
                                 "disposition": null }],
                      "writtenBy": "executor (delegated)", "checkedBy": "separate-agent", "result": "blocked" }],
  "mergeAuthority": { "scope": "cycle", "grantedAt": "<iso>" },
  "manualGate": [{ "id": "M1", "item": "device flow: plan edit on the owner profile", "from": "G11",
                   "kind": "check", "closableBy": "owner", "covers": ["apps/mobile/src/plan/**"],
                   "outcome": "failed", "loop": 1, "tree": "<tree id it ran on>", "at": "<iso>", "by": "owner",
                   "evidence": "<the owner's own words>" }],
  "signOff": { "docs": ["docs/design/orders-model.md"], "where": "branch:design/orders-model", "reviewed": "existing design (critic-only)",
               "criticRounds": 3, "unresolved": 0, "by": "owner", "words": "<the owner's words>", "at": "<iso>" },
  "handoff": { "from": "<archived gate log path>", "designDocs": ["docs/design/orders-model.md"],
               "reviewFocus": [] },
  "sizeEvidence": ["src/a.py:41", "src/b.py:88"],
  "baseline": { "capturedOn": "<base-sha>", "source": "local",
                "run": null,
                "failing": ["suiteA#case", "..."], "flaky": [],
                "coverage": { "backend": { "percent": 78.1, "runStartedAt": "<iso>", "reportMtime": "<iso>" },
                              "mobile": "unmeasured: <reason>" },
                "unrunnableHere": [{ "suite": "suiteB", "reason": "no database reachable",
                                     "startupError": "<the suite's own init error, before any test ran>",
                                     "probe": "<dependency ping> → connection refused",
                                     "capturedAt": "preflight" }] },
  "coverage": { "backend": { "result": "pass", "percent": 84.2, "floor": 78.1, "threshold": 80,
                             "report": "apps/backend/build/reports/jacoco/test/jacocoTestReport.xml",
                             "format": "jacoco", "runStartedAt": "<iso>", "reportMtime": "<iso>" },
                "web": "n/a: no coverage config" },
  "testReports": { "G5": { "backend": { "result": "pass", "report": "build/test-results/test/TEST-*.xml",
                                       "runStartedAt": "<iso>", "reportMtime": "<iso, oldest report file read>",
                                       "treeBefore": "<tree id>", "treeAfter": "<tree id, equal to gateTrees.G5>",
                                       "newTests": ["OrderServiceTest#rejectsForeignOwner"], "method": null,
                                       "missing": [], "deferred": [] },
                           "web": "n/a: G4 verified by execution, no test run",
                           "wearable": "deferred: wearUiTests unrunnableHere" } },
  "releaseSmoke": { "mobile": { "result": "pass", "tree": "<tree id, equal to gateTrees.G9>",
                                 "artifact": "<path> sha256:<digest> (release variant)",
                                 "installed": "<installed path> sha256:<digest> | versionCode <n>",
                                 "releaseForm": { "debuggable": false, "mapping": "<shrinker mapping path>" },
                                 "device": "<emulator or device>",
                                 "flows": [{ "flow": "login", "evidence": "<log or screenshot path>" }],
                                 "deferred": [{ "part": "signature-bound login", "reason": "no release key; ran on substitute signing" }] },
                    "wearable": { "result": "deferred", "tree": "<tree id>", "reason": "no emulator could start",
                             "buildLog": "<release-form build log>", "deviceAttempt": "<start attempt log>" },
                    "backend": "n/a" },
  "visualCheck": { "mobile": { "result": "owner-confirmed", "tree": "<tree id it was confirmed on>",
                               "preLoopTree": "<tree id before the loop>",
                               "profiles": ["owner phone 1080x2340 450dpi font 1.3 light"],
                               "checked": ["summary card hierarchy", "touch target", "largest font scale"],
                               "owner": "<the owner's own words>", "writtenBy": "top-level session",
                               "deviceRestore": { "font_scale": "1.0", "wm size": "Physical size: 1080x2340",
                                                  "wm density": "Physical density: 450" },
                               "restored": true, "cleanup": { "labelGrep": "variant A|B|C → 0 hits",
                                            "diffStat": "<git diff --stat preLoopTree..>: no losing-variant file" },
                               "captures": [] },
                   "backend": "n/a" },
  "models": { "brainstorm": "opus", "design": "opus", "tdd": "sonnet", "implement": "sonnet",
              "review": "opus", "review.wave": "sonnet", "qa": "sonnet", "ship": "sonnet" },
  "effort": { "design": "xhigh", "tdd": "medium", "implement": "low",
              "review": "high", "review.wave": "medium", "qa": "medium", "ship": "low" },
  "leftovers": { "low": "continue", "medium": "fix-verify", "by": "user" },
  "fixVerify": { "G8": { "at": "<iso>", "verifiedBy": "<agent id>" } },
  "kitVersion": "0.3.51",
  "findings": { "file": "<path of the findings list>", "fixing": ["F1", "F4"] },
  "identityOk": true,
  "stack": { "below": 174, "belowHead": "<sha this branch was cut from>" },
  "targets": [{ "branch": "release/store", "needed": true, "pr": null, "reason": "<the user's words, or null>" }],
  "relaxes": [{ "id": "X1", "blocks": "<what is rejected or forbidden today>", "where": ["<path:line>"],
                "evidence": "<tests, docs, history found, or none>", "intended": false, "decision": "relax",
                "answer": "<the user's words>", "by": "user", "at": "<iso>" }],
  "owner": { "token": "<random, also in the orchestrator's brief>", "agentId": "<host agent id, null for the top-level session>", "session": "<session id or null>",
             "startedAt": "<iso>" },
  "dispatches": [{ "agentId": "<host agent id>", "stage": "sc-review",
                   "expects": "<state.artifactDir>/<artifact>", "dispatchedAt": "<iso>", "endedAt": null }],
  "checkpoint": { "at": "<iso>", "stage": "sc-implement", "task": "<current sub-task; what is left>",
                  "uncommitted": ["<path>"], "locks": ["<lock path>"],
                  "pids": [{ "pid": 4321, "startedAt": "<iso>", "cwd": "<path>" }] },
  "reviewJobs": [{ "id": "<host job id>", "agent": "<external reviewer name>",
                   "lens": "external-adversarial", "status": "running", "startedAt": "<iso>",
                   "endedAt": null, "snapshot": "<state.artifactDir>/<artifact>",
                   "treeMoved": null,
                   "processes": [{ "pid": 4321, "startedAt": "<as the OS reports it>", "cwd": "<worktree>",
                                   "command": "<command line>", "shared": false }],
                   "resultPath": "<state.artifactDir>/<artifact>" }],
  "waveBarriers": [{ "wave": 0, "tree": "<tree id at the green barrier>",
                     "worktree": "<path the barrier was taken in>", "tier": "L", "superseded": false,
                     "fixRound": false }],
  "waveReviews": [{ "wave": 1, "from": "<tree id of the previous barrier, or the base>",
                    "tree": "<tree id of this barrier>", "model": "sonnet", "effort": "medium",
                    "refuter": { "model": "sonnet", "effort": "medium" },
                    "cold": ["<cold-pass finding, verbatim>"],
                    "findings": { "critical": 0, "high": 0, "medium": 1, "low": 2 },
                    "refutedItems": [{ "item": "<finding>", "where": "src/b.py:12",
                                       "refutation": "<evidence: path:line or command → output>" }],
                    "refutedCarried": { "critical": 0, "high": 1 }, "routedTo": null, "superseded": false,
                    "unresolved": [{ "item": "<finding>", "severity": "medium",
                                     "where": "src/a.py:41", "design": false }] }],
  "reviewFocus": [{ "id": "RF1", "input": "<this feature's concrete input or state>",
                    "impliedBy": "<the criterion or design line that implies it>",
                    "uncovered": "<why no test covers it: path:line, or search → no hits>",
                    "expected": "<the behaviour a user would expect>", "source": "sc-design",
                    "superseded": false,
                    "pinnedBy": "<test id, seen failing first> | n/a: <layout/copy/config verification>",
                    "cold": { "raised": false, "finding": null, "pinHolds": true,
                              "evidence": "<path:line>", "tree": "<tree id G8 read>" },
                    "verify": { "by": "quality lens (scoped)", "model": "opus", "effort": "high",
                                "outcome": "covered: <pinnedBy>",
                                "evidence": "<assertion path:line> · <construction call path:line>",
                                "pinFixedBy": null, "pinFixEvidence": null } }],
  "unverifiable": [{ "id": "UV1", "source": "cold", "tree": "<tree id the reader read>",
                     "item": "<the doubt, one sentence>", "where": "src/a.py:41",
                     "needs": "<spec line, cross-task fact or runtime observation that settles it>",
                     "whyNotChecked": "spec-only | spans-tasks | needs-running-system",
                     "postList": false, "sameAs": null,
                     "disposition": { "by": "triage (orchestrator)", "model": "opus", "effort": "high",
                                      "outcome": "cleared: <cited reason>",
                                      "evidence": "<path:line, spec line, or command → output>",
                                      "parked": false } }],
  "bakeOff": { "offer": { "askedAt": "<iso>", "answer": "yes | no | none | null" },
               "stances": ["mvp-first", "risk-first", "performance-first"],
               "criteria": [{ "name": "reversibility", "weight": "high" }],
               "judgeLenses": ["algorithm", "cold"],
               "candidates": [{ "stance": "risk-first", "docPath": "<path>",
                                "verdict": "winner", "reason": "<why it won or lost>" }],
               "grafts": [{ "from": "mvp-first", "what": "<the piece>", "why": "<one line>" }],
               "converged": false },
  "gitFreeze": { "active": false, "branch": null, "since": null, "releasedAt": null, "reason": null,
                 "releaseOn": "snapshot", "releasedBy": null },
  "parked": { "reason": "waiting on product for the rate-limit numbers", "resumeStage": "sc-brainstorm",
              "at": "<iso>", "holds": { "reviewJobs": [], "gitFreeze": false } },
  "reconcile": [{ "at": "<iso>", "recordedStage": "sc-implement", "continueFrom": "sc-tdd",
                  "mismatches": ["tests exist but G4 not recorded: src/test/RateLimitTest.java"],
                  "cleared": [] }],
  "debug": [{ "gate": "G6", "failure": "RateLimitTest#burst", "round": 2,
              "repro": { "command": "<the gate's real command>", "exit": 1 },
              "hypothesis": "<one cause>", "evidence": "<path:line or command → output>",
              "change": "<the one minimal change>", "result": "rejected",
              "tree": "<tree id the re-run ran on>",
              "revert": "git apply -R <scratch>/change.patch · tree back to <pre-change tree id>",
              "at": "<iso>" }],
  "criteria": [{ "id": "C1", "text": "<exact text>", "source": "g1" }],
  "rulings": [{ "id": "R1", "at": "<iso>", "kind": "test-vs-design",
                "test": "src/test/RateLimitTest.java:42", "design": "docs/design.md:17",
                "criteria": [{ "id": "<criterion id>", "text": "<exact text>" }],
                "ruling": "design", "by": "orchestrator", "reason": "<one sentence>",
                "tree": "<tree id the ruling was made on>", "supersedes": null }],
  "siblingGuards": [{ "at": "<iso>", "gate": "G8", "baseSha": "<base commit>", "host": "cli:gh",
                      "outcome": "checked",
                      "siblings": [{ "pr": 142, "state": "open", "guardFiles": ["src/__snapshots__/a.snap"],
                                     "overlap": ["src/ui/**"], "outcome": "none" }] }],
  "telemetry": { "upgrades": ["auth → security lens: high→top"],
                 "stages": { "review": { "tier": "top", "model": "opus", "effort": "high",
                                         "tokens": null, "cost": null },
                             "design": { "tier": "high", "model": "opus", "effort": "xhigh",
                                         "candidates": 3, "stances": ["mvp-first", "risk-first",
                                         "performance-first"], "tokens": null, "cost": null } },
                 "implStatus": [{ "round": 1, "brief": "backend: rate limit", "gate": "G5",
                                  "agent": "fresh", "status": "BLOCKED", "reason": "missing context",
                                  "concerns": ["<actionable sentence>"],
                                  "notVerified": [{ "item": "full suite not rerun after the last edit",
                                                    "coveredBy": "G6: <command> → 0" }],
                                  "route": "re-dispatch with context", "change": "added the error contract",
                                  "tier": null, "model": null }] } }
```

`baseline.source` is `local`, `ci` or `ci-status-only`. Under a CI source `baseline.run` holds the run
reference (`ref`, `commit`, `job`, `report`, `rechecked`); under `ci-status-only` every failure blocks unless
its suite is in `run.rechecked`, and `failing` holds entries only for rechecked suites. A `failing` entry is a
bare case id (captured at PREFLIGHT) or `{ "case", "capturedAt": "<stage>" }` (added by a recheck);
`flaky` cases are never exempt — a recheck replaces a suite's `failing` entries, it does not exempt `flaky`.
Shape and rules: `${CLAUDE_PLUGIN_ROOT}/docs/test-baseline.md`.

`gateTrees[G]` is the **tree identity** of the worktree a tree-dependent gate (G5, G6, G7, G7b, G8, G9) was
judged on, written with its `pass` (or `checklist`/`degrade`) by the stage that sets it. It is a tree, not
`HEAD`, because the code stays uncommitted until sc-ship: a `HEAD` sha would not change when the judged code
did. A pass without a tree cannot be shown to cover the tree that ships, so the reconcile treats it as
evidence gone. `gitFreeze.releasedBy` names who released the freeze: `"self"`, or the branch of another
cycle that released it (§Parking).

### Tree identity

**Before G12 (#154):** any difference outside the docs globs after G9 ran (UI or contract files are typical), including
base-merge conflict resolutions, invalidates G9 even when the merge was clean; sc-ship checks this
mechanically before opening the PR and clears G9 so QA re-runs.

Stage everything — tracked, modified and untracked, minus ignored files and this run's state — into a
throwaway index and write it as a tree. The real index is never touched, and the pathspecs are anchored at
the repo root so the id does not depend on the current directory:

```bash
idx="$(mktemp -d)/index"
GIT_INDEX_FILE="$idx" git read-tree HEAD &&
GIT_INDEX_FILE="$idx" git add -A -- ':/' &&
GIT_INDEX_FILE="$idx" git rm -r -q --cached --ignore-unmatch -- ':(top).claude/ship-cycle' &&
GIT_INDEX_FILE="$idx" git write-tree      # → the tree id
rm -rf "$(dirname "$idx")"
```

The state dir is dropped with `rm --cached` rather than an `:(exclude)` pathspec: when it is gitignored, an
exclude naming it makes `git add` exit 1 and the chain yields no id. Treat an empty id as a failed check, never
as a match. The writer and the reconcile run exactly this, so equal ids mean an equal worktree. Committing does
not change the id (with the state dir untracked, a clean worktree's id is `HEAD^{tree}`), so sc-ship's
commits keep every recorded tree valid. The one allowed difference is the docs sc-ship adds at G10: a recorded tree still holds when

```bash
git diff --quiet <recorded tree> <current tree> -- ':/' <one ':(exclude,top)<glob>' per docs glob>
```

exits 0, with the docs globs from overlay `changeNature`'s docs rule, anchored at the root (no overlay:
`README.md`, `CHANGELOG.md` and `docs/` only — a bare `*.md` would also excuse edits to markdown that *is*
code, such as skill files). Any other difference clears the gate. Ignored, untracked files (`.env`, build
output) are outside the id by design: changing only those does not invalidate a gate.

`route` is the plan confirmed at G1 (§ship-cycle — Route plan): one entry per stage after sc-brainstorm,
`"run"` or `"skip: <reason>"`; `sc-implement`, `sc-review` and `sc-ship` are always `"run"`, and `sc-tdd`
skips only for layout, copy or config. A skip becomes `gates.<G> = "n/a: route — <reason>"` when the stage is
reached. `basis` is `size`, `risk` and `nature` at confirmation: a larger size, or a risk tag or nature not in
it, invalidates every skip. `lenses` and `qa` are what sc-review (with the floor) and sc-qa run. It only
grows: entries turn from `skip` to `run` and lenses are added, never the reverse. Absent on a cycle started
before 0.3.13 — stages then decide from the tier as before.

`route.routing` explains the model and effort the user confirmed at G1, one row per stage the route runs,
keyed like the stage entries of `models` — `tier`,
`why`, `upgrade` and `belowTier` (a reason when the row sits below the stage's documented tier, else
`null`) — and `route.tierMap` is `"overlay"` or the tier → model object the orchestrator chose without an
overlay `tierMap` (§`${CLAUDE_PLUGIN_ROOT}/docs/model-routing.md` — Shown at G1). The models and effort
themselves stay in `models` and `effort`. A change after G1 logs a `route` row naming the `models.<k>` /
`effort.<k>` keys it changed; lowering a row needs the user's re-confirmation. Absent on a cycle started before 0.3.23.

`designReview` (written by sc-design from each **finished** critic report — never before the critic
returns) is append-only, one entry per round: `round` (numbered on across loop-backs), `mode` (`full`,
`delta` or `verify`) with `why` (the reason a later round ran full, else `null`), the `snapshot` the critic read and the
one it was diffed from (`diffFrom`, `null` on a full round), `changedShare` (added + deleted lines over the
larger snapshot's line count, `null` on round 1), the round's `objections` — a `severity`, and `status` as the critic ruled
(`open`, `resolved` or `withdrawn`) and the architect's `answer` (`fixed: <where>` or `disputed: <evidence>`,
input to the next round) — and `decisionQuestions` (a confirmed decision the critic asked the user to
reopen, with the answer). `designReview.decisions` lists what the user confirmed during design, written
only from the user's own turn with their words verbatim (`by: "owner"`, `ownerPresent` true); no round
reopens them. G3 needs the last entry to have no `open` objection. A snapshot file that is gone makes the
next round full. Rules: §sc-design — Repeated critic rounds. Absent on a cycle started before 0.3.24.

`crossArtifact` (written by sc-design, sc-implement and sc-ship, one entry per run of the check or per
recorded non-trigger) is append-only: the `stage`, the `tree` it read (§Tree identity), the `claims` with
their grep `terms`, the `scope` grepped, every `hit` with `where` (`path:line`), `verdict` (`consistent`,
`contradicting` or `stale`) and `disposition` (`null`, `fixed` after a re-run read it consistent, or
`filed: #NN` for an artifact the cycle does not own), `writtenBy`, `checkedBy` (`separate-agent`,
`orchestrator` or `owner` — never the writer) and `result` (`clear`, `blocked`, or `n/a: <reason>` when the
trigger did not apply). G2/G3, G5 and G10 need their stage's latest entry, on the tree the gate passes on (or, for a
G5 `checklist`, is recorded on), to be `clear` or `n/a: <reason>`; no entry is not a pass. Each run also writes a `cross-artifact` gate-log row. Rules:
`${CLAUDE_PLUGIN_ROOT}/docs/cross-artifact-check.md`. Absent on a cycle started before 0.3.25.

`testReports` (written by sc-implement, the gate owner, for every G5/G6 gate run; read by sc-implement
when it sets `gates.G5`/`G6`, by the resume reconcile, and by `/status`) holds one entry per gate and per
nature: `result` (that gate's verdict for the nature: `pass`, `fail` or `undetermined`), `report` (path or
glob; `null` only for a runner with no machine-readable report), `runStartedAt`, `reportMtime` (the oldest
report file read; `null` with no report), `treeBefore`, `treeAfter`, `newTests` (every test id the cycle's
diff adds against the base), `method` (how ids were mapped or listed, when not the report's own case ids),
`missing` (in `newTests`, not executed in the report) and `deferred` (in a `baseline.unrunnableHere` suite;
never Green). A nature G4 verified by execution holds `"n/a: <reason>"`; a nature whose suites are all
unrunnable here holds `"deferred: <suite>[, <suite>…] unrunnableHere"` naming every suite, which makes that gate `checklist`, never `pass`. `result` is `undetermined`
when no report was written, `reportMtime ≤ runStartedAt`, `missing` is non-empty, either tree id is empty,
or `treeBefore ≠ treeAfter`. A G5/G6 `pass` needs every nature's entry `pass` or `n/a`, with one
`treeAfter`, equal to `gateTrees[G]`. Precedence: any `fail` entry makes the gate `fail`; any `undetermined`
entry or missing nature records no value, as do entries on more than one `treeAfter`; else a `"deferred: …"`
string entry or a non-empty `deferred` id list makes it `checklist`, with `gateTrees[G]` the shared
`treeAfter`, or, when every nature is deferred, the tree the build ran on. A `"deferred: …"` string is valid
only when every suite of the nature is in `baseline.unrunnableHere`. A cycle started before 0.3.34 may hold
a G5/G6 `pass` with a non-empty `deferred` id list: the resume reconcile clears it and sc-implement
re-records it as `checklist`. Absent on a cycle started before 0.3.32. Rules: §sc-implement — A test
report counts only if this run wrote it.

`manualGate` (written by sc-ship at G12 for every pre-merge manual-gate item, and again for each outcome;
read by sc-ship at G12 and its pre-merge re-check, for the Manual gate line and the merge stop, by the
resume reconcile, and by `/status`) holds one entry per item: `id`, `item` (the observable check), `from`
(the gate that deferred it), `kind` (`check` or `notice`), `closableBy` (`owner`, `reviewer`, `ci` or
`agent`), `covers` (globs; absent means every file), `outcome` (`pending`, `passed`, `failed` or `waived`;
a `notice` has none), `loop` (the originating gate's `loops` value its last failure set — for a report failing items from several gates, the earliest one's, §sc-ship; `null` if none),
`tree` (the tree identity it ran on), `at`, `by` and `evidence` (the user's own words, or the command, its
exit code and the capture). A re-run updates `outcome`, `loop`, `tree`, `at`, `by` and `evidence`; the
earlier outcome survives only in the gate log. Entries are never cleared by the reconcile; it only moves a
stale `passed` back to `pending` (a stale `waived` too) (§sc-ship — Stale). Absent on a cycle started before 0.3.33, until G12
builds it. Rules: §sc-ship — A pre-merge manual-gate item has an outcome.

`mergeAuthority` (written by sc-ship when the user's own words grant a standing merge authorization; read
by sc-ship at G12 and its pre-merge re-check, and by `/status`) holds `scope` (`cycle` or `session`) and
`grantedAt`. Absent means the user's go per PR (or none: the overlay's `vcs.mergeAuthority` `"none"` means
the kit never merges). `session` needs `"standing"`; `"per-pr"` allows `cycle` only. It never overrides a stop (loop cap, unresolved
Critical/High, owner decision, red required check, failed pre-merge re-check). Absent on a cycle started
before 0.3.30. Rules: §sc-ship — Merge authority.

`route.kind` is `"code"` (the default; absent means the same) or `"design-only"`, with `route.designMode`
(`"architect+critic"` or `"critic-only"`) on the latter. On a design-only route the code stages are
`skip: design-only route`, and `sc-implement` and `sc-review` are the two always-run entries it may skip.
`signOff` (written by sc-ship on a design-only route — `docs` and `where` at G10, the rest at G12) is the
document sign-off that replaces the PR: the `docs` paths, `where` (`outside`, `branch:<name>` or
`merge-wanted`), what was `reviewed`, the `criticRounds`, `unresolved` (must be 0) and the user's acceptance in
their `words` (`by: "owner"`). `handoff` (written at G1 of a code cycle that starts from a signed-off design)
points at the archived log, the carried `designDocs` and `reviewFocus`. Rules:
`${CLAUDE_PLUGIN_ROOT}/docs/design-only-route.md`.

`route.waveCheck` is `"run"` or `"skip: <reason>"` on Tier L waved or multi-stack work and absent
otherwise; it follows the growth-only rule.

`waveBarriers` (written by sc-implement at every green Tier L wave barrier, checked or not) is append-only:
the wave, its tree identity (§Tree identity), the worktree it was taken in, the `tier` at that moment and
`superseded` (set `true` by a re-plan after sc-design). A wave check reads its `from` from the latest
non-superseded entry for the previous wave in the same `worktree`; a re-plan and a confirmed-Critical fix append a second entry for
the same wave.

`waveReviews` (written by sc-implement at each Tier L wave barrier) is append-only, one entry per wave check:
the two barrier tree identities it read (§Tree identity), the model and effort it ran on and its
`refuter`'s, the `cold` findings frozen verbatim before the spec was sent, findings by severity after
verification, the `refutedItems` and the refuted Critical/High still carried (`refutedCarried`), `routedTo`
(`"sc-design"` when a verified design finding stopped the waves, else `null`), the `unresolved` items the
sc-review brief carries to G8, and `superseded` (a re-plan invalidated it). It is advisory: it sets no gate.
Rules:
`${CLAUDE_PLUGIN_ROOT}/docs/wave-check.md`.

`reviewFocus` (written by sc-design with the design, or by sc-tdd when sc-design did not run) holds at most
five per-feature inputs the spec implies and no test exercises (two when sc-tdd writes it); `[]` means
checked and none found, absent means nobody wrote one. Append- or annotate-only after G3 (a rewrite marks
old entries `superseded`). sc-tdd adds `pinnedBy` at G4; sc-review adds `cold` after the cold lens's frozen
blind pass (`null` when no cold lens ran) and `verify` (who verified a missed or uncovered entry, the
outcome, and a fixed pin's failing-first evidence); sc-ship maps each entry at G11 and sc-retro reads them.
Rules:
`${CLAUDE_PLUGIN_ROOT}/docs/review-focus.md`.

`unverifiable` (appended by sc-review from the cold lens and the delta pass, and by sc-implement from a wave
check) holds the doubts a blind reader could not settle from what it may read — not findings, no severity.
sc-review writes each item's `disposition` (`confirmed → finding #<n>`, `cleared: <cited reason>` or
`owner-decision: <the owner's words>` with `by: "owner"`, or `manual-gate: <why no owner>`) before G8, which
requires one on every item; sc-ship re-asserts it at G11 and sc-retro reads them. Rules:
`${CLAUDE_PLUGIN_ROOT}/docs/unverifiable-from-diff.md`. **Older state:** a wave check's "cannot verify" entry
recorded before 0.3.22 sits in `waveReviews[].unresolved` and keeps that path — it is not migrated into
`unverifiable` and not counted twice; it is dispositioned as an unresolved wave item, as it was.

`route.ownerPresent` (asked for UI natures; non-UI natures may set it later by asking — an
unverifiable-from-diff `owner-decision`) says whether the owner will watch the live visual loop or answer.
The narrow async variant exception in visual-check.md step 2 also applies here.
Only `true` permits an `owner-confirmed` visual check; absent or `false` fails closed. Growth via an
owner decision does not reverse a UI owner's explicit `false` for the visual loop. It has its own rule,
not the growth-only one: `false → true` is allowed only by asking the owner, and a nature that grows to a UI
nature re-asks it (or sets `false`).

`debug` (written by sc-implement from each fix report, for a red G5–G7b, a red wave barrier or a G9
`fail`) is append-only, one entry per hypothesis tested: the `gate` and `failure` it belongs to, the
reproducing command and its exit code, the hypothesis with its evidence, the one change, the `result`
(`confirmed` / `rejected` / `undetermined`), the tree the re-run ran on and the `revert` of a rejected
change. Later fix briefs for the same
failure carry its rejected entries; three rejected route as `BLOCKED` (design defect). It sets no gate.
Rules: `${CLAUDE_PLUGIN_ROOT}/docs/red-gate.md`.

`artifactDir` (written by PREFLIGHT; read by every stage and resume) is `state.artifactDir`.
Default `${XDG_CACHE_HOME:-~/.cache}/ship-cycle/<branch-slug>/`; outside every checkout and scratchpad.
Overlay `env.artifactDir` overrides it with a path template containing `<branch-slug>`.
`state.artifactDir` and the epic dir must be outside the feature worktree and every per-stack worktree.
In the main checkout both must be git-ignored (`git check-ignore -q`); else refuse and use the default.
Absent on a cycle started before 0.3.38. Rules: §ship-cycle — State-file handoff.

`owner`, `dispatches` and `checkpoint` (written by whoever runs or spawns the work; read by the coordinator,
resume and `/status`) record who runs the cycle, which stage agents are out, and where a stage stands inside
itself. They are claims to check, not evidence that anything is running: no gate reads them. `checkpoint` is
`null` between stages. Absent on a cycle started before 0.3.43, which reads as "unknown owner".
Rules: §`${CLAUDE_PLUGIN_ROOT}/docs/cycle-ownership.md`.

`leftovers` (written at G1; read at the cap of G3 and G8) is the user's answer about small leftovers. `fixVerify`
(written by sc-design or sc-review before the pass; read before any other) marks a gate's one pass as used, so a resume
cannot take a second; before 0.3.54 it was `lowOnlyPass`, G8 only. Rules: §convergence.md.

`reviewJobs[].processes` (written by sc-review at launch and at job end; read by sc-ship at G13) lists the OS
processes the reviewer started; G13 stops only these (#169). `env.host.mergeMethod` (written by sc-ship before
the merge; read by later merges of the cycle) is the resolved or user-chosen method (#170). Both are absent on a
cycle started before 0.3.45: G13 then stops nothing and reports what it finds.

`kitVersion` (written by PREFLIGHT; read by resume) is the plugin version that started the cycle. Resume reports
a difference and never acts on it by itself. Absent on a cycle started before 0.3.46.

`relaxes` (written by sc-brainstorm at G1, or by the stage that finds the relaxation; read by the sc-design
critic and sc-review's triage) holds one entry per existing block the change removes or loosens. `intended` and `decision` are
`null` until the user answers; only `decision: "relax"` with the user's words lets the relaxation proceed, whether
the rule was intended (a knowing change) or not. `"keep"` ends that part of the goal. Absent when nothing is relaxed, and on
a cycle started before 0.3.44. An entry from 0.3.44 to 0.3.46 has no `decision`: `intended: false` with the user's
words reads as `relax`; anything else is asked again. Rules: §sc-brainstorm — Relaxing an existing block.

`findings` (written at G1 when a findings list is the input; read by sc-ship) points to the list and names the ids this
cycle fixes (§review-only.md). `identityOk` (written by sc-ship before the first push to a repository the user does not
own) is the user's answer, never the address. `stack` (written when the branch is cut from another open PR's branch;
read by sc-ship at the PR, the merge and G13) and `targets` (written at G1 when overlay `vcs.maintainedBranches` is
set, `pr` by sc-ship; read at G12 and G13) follow §pr-sets.md. All four are absent when they do not apply, and on a cycle
started before 0.3.48.

`epic` (written by sc-brainstorm at G1; read by every epic stage and resume) is `state.epic: { file, pr }`.
`state.epic.file` is the epic JSON path; `state.epic.pr` is this cycle's plan id, `P<n>`.
Absent on a cycle started before 0.3.38. Rules: §ship-cycle — Epic coordination.

### Epic file

The file is `<epic dir>/epic.json`; overlay `epic.dir` overrides the default epic directory:
`${XDG_CACHE_HOME:-~/.cache}/ship-cycle/epic-<slug>/`, outside every checkout and session scratchpad.
The epic directory follows the artifact directory rule above.
The G1 writer creates it on confirmation; each PR reads it, and sc-ship updates carries and handoffs.

```json
{ "goal": "<epic goal>",
  "plan": [{ "id": "P1", "title": "...", "status": "active", "branch": "...", "pr": "...",
             "dependsOn": [] }],
  "current": "P1",
  "decisions": [{ "id": "E1", "text": "...", "by": "...", "at": "<iso>" }],
  "carries": [{ "id": "K1", "from": "P1", "finding": "...", "target": "P2", "status": "open",
                "evidence": "..." }],
  "handoffs": [{ "from": "P1", "at": "<iso>", "log": "<archived gate log>",
                 "artifactDir": "<path>", "notes": "..." }],
  "stallMinutes": 60 }
```

Plan status is `planned` | `active` | `merged` | `dropped`; `dependsOn` is an array of plan ids.
Carry target is `P<n>` | `issue:<n>` | null; status is `open` | `fixed` | `retargeted` | `filed` | `obsolete`.
Ids (`P<n>`, `E<n>`, `K<n>`) are unique and never reused; plan items and carries are never deleted.
Change their status instead. `current` names the current plan item.
Decisions bind later PRs: each later G1 lists them.
Contradicting a decision needs the user's words and a new `E<n>` whose text supersedes it.
Plan edits (split, add, drop) need user confirmation, an active cycle `route` row and a new `decisions` entry.
Retarget only to a later plan item whose status is `planned` or `active`; never `dropped` or `merged`.
Before dropping a plan item, resolve every carry targeting it: fix, retarget to an eligible item, file, or mark `obsolete`.
The final plan item is the last item not `dropped`.
**Reverting a merged item (#208)** is a new plan item with its own cycle and PR, backed by a `decisions` entry
in the user's words. The original keeps `merged`; the new item names it in `"reverts": "P<k>"`,
and at the revert's G13 the original gets `"revertedBy": "P<n>"`.
A carry whose subject was removed becomes `obsolete`, with that decision's id in `evidence`; nothing else may use it.

`offEqualsBase` (written by sc-qa; read by G9, resume and `/status`) records the OFF-path comparison.
It is a map keyed by flag: `{ "<flag>": { result, evidence, baseSha, tree } }`.
Each `state.offEqualsBase[<flag>].result` is `pass`, `fail` or `degrade`.
`evidence` is the screenshot or render diff; `baseSha` is the compared base commit; `tree` is the QA tree.
Every flagged nature must pass for `pass`; any difference wins as `fail`, else any cannot-run is `degrade`.
Aggregate evidence within each flag's entry; never overwrite an earlier failure with a pass.
Absent on a cycle started before 0.3.37. Rules: §sc-qa — Flag-OFF comparison.

`flagFlip` (written by sc-brainstorm at G1; read by sc-ship at G12) is `state.flagFlip: "<flag>"`.
It marks a diff changing that flag's default to ON; G12 reads its committed ledger.
Absent on a cycle started before 0.3.37. Rules: §sc-ship — PR (G12).

`pendingDecisions` (written by the orchestrator; read by sc-design, sc-ship, resume and `/status`)
records `id: "D<n>"`, `question`, `options`, `default`, `artifact`, `askedAt`, `gate`,
`answeredAt: null`, `answer: null`, `by: null`; `artifact` is the file holding options, mockups included.
Answers live only at `state.pendingDecisions[].answer`, with `answeredAt` and `by: "user"` on that entry.
An entry is pending while `answeredAt` is null; resume keeps every entry as is.
An optional `kind: "post-gate-change"` (#150) marks an entry the orchestrator created because a user-confirmed
G1 decision or a G3 design rule was changed after its gate; `default` is the confirmed original. Only such
an entry blocks G8 while pending; entries without `kind` are ordinary async-owner decisions.
Absent on a cycle started before 0.3.37. Rules: §ship-cycle — Asynchronous owner decisions.

`budget` (written by the orchestrator at PREFLIGHT; read by routing, sc-review and stage dispatch)
copies only supplied overlay values into `state.budget`: `maxLensAgents`, `maxConcurrentAgents`,
`deltaReReview` and `reReviewTier`; absent keys keep today's behaviour. Show these values at G1.
Later edits are route changes: append a `route` log row; raising a cap is cost growth, lowering is not.
Absent on a cycle started before 0.3.37. Rules: §ship-cycle — Budget routing.

The flag ledger is a committed JSON array at `changeNature[].flagged.ledger`, repo-relative;
default `.claude/ship-cycle/flags/<flag>.json`. It survives PRs; branch state is deleted at G13.
Each ledger item is `{ id: "F<n>", item, from: "<PR or branch>", addedAt,
status: "open"|"passed"|"waived", evidence, by }`. Ids are unique in the ledger and never reused.
Ledger items are never deleted or renumbered.
At G12 of every PR touching a flag ledger, and always on the flip PR, compare it with the base branch copy.
Every base item id must still exist with the same `item`; missing or rewritten items fail G12.
Only open→passed (with evidence) or open→waived (user's own words, `by:"user"`) may change status.
Any other status transition fails G12; unchanged statuses are allowed.
The exact ledger result path is `[<item index>].status`; this is not a branch-state field.

`requiredSources` (written by the top-level orchestrator at G1 and the consuming gate;
read by G2/G3, G11, resume and `/status`) records `id`, `stage`, `gate`, `kind`, `ref`,
`result`, `evidence` and `by`. Gate is `G2/G3` or `G11`; kind is `skill`, `file` or `url`.
Result is `pending`, `verified`, `missing` or `unverifiable: <reason>`.
Evidence is null or `<transcript path>:<line>`; by is null or `user`.
Evidence is a transcript line, not a tree: no tree staleness.
Absent on a cycle started before 0.3.36. Rules: §ship-cycle — Route plan.

`qaTargets` (written by the orchestrator at G1 from the user's named targets when overlay targets are absent;
read by sc-qa) records `name`, `kind`, `match`, `writable` and `by:"user"`.
Kinds are `account`, `device` or `backend`; match is account id/e-mail, device serial/AVD name or backend URL.
Absent on a cycle started before 0.3.36. Rules: §sc-qa — Write targets and environment restore.

`qaEnv` (written by sc-qa; read by G9, G12, `/status` and resume) records the prior
`emulator`, `build` and `settings` before changes, then `restored` after read-back.
Restored is absent while pending, true only on equal read-backs, or `mismatch: <key>`.
Absent on a cycle started before 0.3.36. Rules: §sc-qa — Write targets and environment restore.

`rulings` (written by the orchestrator; read by sc-implement, sc-review, sc-ship and `/status`) is
append-only, one entry per test-vs-design ruling: `id`, `at`, `kind`, the `test` and the design clause as
`path:line`, the `ruling` (`design` or `test`), `by` (`orchestrator` or `user`), `reason` and the `tree`.
Absent on a cycle started before 0.3.35. Rules: §sc-implement — A test that contradicts the design.
Criterion ids are `C<n>`, unique within the cycle, assigned in recording order, never renumbered or reused.
Editing a criterion keeps its id and changes `text`, making the snapshot stale; removed ids stay retired.
`source` is `g1` or `design-derived`. Rulings' `criteria[].id` refer to `state.criteria[].id`.
Legacy state with criteria without ids (or no `criteria` field): resume reconcile assigns ids once
in recorded order and writes a reconcile entry. Until then, no ruling tracing to criteria may be reused:
treat the criterion as missing → new ruling with `supersedes`.
Each ruling snapshots every traced G1 criterion in `criteria` as `{ "id": "<criterion id>",
"text": "<exact text>" }`; use `[]` when none. G1 criteria live in state, excluded by Tree identity.
Reuse requires every snapshot text to equal that criterion's current text in state, matched by `id`.
A changed or missing criterion requires a new ruling with `supersedes: "R<n>"`.
Before reuse, sc-implement compares the ruling tree against the current tree identity (§Tree identity):

```bash
git diff <ruling tree> <current tree id> -- \
  <cited test file> <cited design file>
```

The current tree includes uncommitted and untracked files; any change to the cited lines changes premises.
The cited test lines, design clause and any G1 criterion it traces to must be unchanged.
Changed premises require a new ruling with `supersedes: "R<n>"`; the default is `null`.

`siblingGuards` (written by the orchestrator at each check; read by G8, G12, `/status` and the PR body)
holds one entry per check: its `gate`, the `baseSha` and `host` it ran on. Its
check-level `outcome` is `checked` or `unchecked: <reason>`; `siblings` may be `[]`.
Each overlapping sibling PR keeps its `state`, `guardFiles`, `overlap` and per-sibling
`outcome` (`none`, `rebased`, `reason: <text>`). An unchecked G12 or pre-merge check creates
the agent-closable manual item defined in §ship-cycle Stage 0.9; passing requires a later checked entry
on the current `baseSha` with no unresolved overlap, recorded as evidence (`at`, `baseSha`) by the agent
with command, exit code, capture and a `manual-gate` log row (§sc-ship). If the host can never enumerate,
the user may waive the item in their own words naming its `id`.
A check counts for its gate only at that gate on the current `baseSha`; G12
always re-runs, so the reconcile has no row for it. Absent on a cycle started before 0.3.35. Rules:
§ship-cycle — Stage 0.9.

`parked` is `null` unless `stage` is `parked` (§Parking). `reconcile` is append-only, one entry per resume
(§Resume reconcile).

`coverage` (written at G6) and `baseline.coverage` (written at PREFLIGHT) hold one entry per nature;
values and rules are in sc-implement G6.

`releaseSmoke` (written at G9) holds one entry per nature: an object — `result` `pass`/`fail`/`deferred`,
its `tree` (must equal `gateTrees.G9`), artifact and installed-package identity, release-form indicators,
evidence per flow, any `deferred` parts — or `"n/a"` (diff did not touch `appliesTo`) / `"n/a: <reason>"`
(no config). Any deferral goes on the pre-merge manual gate. Rules are in sc-qa — Release-artifact smoke.

`visualCheck` (written by sc-implement for every nature in `state.nature`) holds one entry per nature:
`result` `owner-confirmed` / `agent-captured` / `"unverified: <reason>"`, the `tree` it was judged on and the
`preLoopTree` (reset by every loop that builds variants), the profiles, what was checked, the owner's words
and `writtenBy` (owner-confirmed only; **advisory** — G11 re-verifies the owner words in the top-level
conversation, and `owner-confirmed` needs `route.ownerPresent === true`, except for the async variant rule),
the prior device values
in `deviceRestore`, the prototype `cleanup` check, and capture paths in `state.artifactDir` — or `"n/a"`
(not a UI nature). Anything but `owner-confirmed` goes on the pre-merge manual gate. Rules are in
`${CLAUDE_PLUGIN_ROOT}/docs/visual-check.md`.

`visualCheck[<nature>].restored` is `true` or `"mismatch: <key>"`, beside `deviceRestore`, never inside it.
It is absent while pending; read-back covers only the saved values in `deviceRestore`.

## The slug

`<branch-slug>` is the branch transformed by **exactly** `tr '/' '-'` — no case change, no other
substitution. The transformation is specified this precisely because the writer (PREFLIGHT) and every
reader (`/status`, `/resume`, `/ship`, the freeze scan) must derive the same name independently; any
looseness and they disagree about which file is the cycle's.

## Where it lives, and why `/status` must run there

The file lives in the **cycle's own working directory** — its worktree if PREFLIGHT created one, else the
main checkout. `/status`, `/resume` and `/ship` therefore run **from that directory**, so
`git branch --show-current` names *this* cycle.

Because each cycle owns a branch-named file, concurrent cycles on different branches coexist without
clobbering a shared file, and each file owns its own `loops` (per-cycle loop caps for free). Implementer
sub-worktrees carry no cycle state; only the orchestrator's cwd does.

## Collision guard

The slug is lossy: `feat/x` and `feat-x` both become `feat-x`. The JSON `branch` field is the exact record.
On init, if the target file already exists with a **different** `branch`, refuse or warn rather than
clobber another cycle.

Reusing one branch for a **new** goal overwrites its prior completed file. That is acceptable: state is
gitignored run-state, and the PR plus git history hold the real record. The same guard applies to the gate
log (§Gate log): its header names the exact `branch`, and a log whose header names a different branch is
not appended to.

## Stage values

`stage` is exactly one of these; the validator rejects any other value written as `stage`, `resumeStage`,
`recordedStage` or `continueFrom` in the kit.

<!-- stage-vocabulary -->
`sc-brainstorm`, `sc-design`, `sc-tdd`, `sc-implement`, `sc-review`, `sc-qa`, `sc-ship`, `parked`,
`complete`, `failed`, `cancelled`
<!-- /stage-vocabulary -->

The seven stage skills are mid-pipeline; `parked` is a deliberate pause (not terminal); `complete`, `failed`
and `cancelled` are terminal.

`branchCreated` is `true` only when PREFLIGHT created the branch; absent (a pre-0.3.13 or migrated file) is
treated as `false`, so a cancel cleanup keeps the branch.

## Resume and selection

Read `.claude/ship-cycle/<current-branch-slug>.json`:

- a mid-pipeline `stage` → resume that cycle (reconcile first, §Resume reconcile);
- `parked` → **ask "resume or replace?"** — PREFLIGHT with a new goal never resumes it silently and never
  overwrites it silently, because the file is the only record of where the cycle paused. `/resume` is the
  explicit "resume";
- `complete` / `failed` / `cancelled` / absent → a fresh cycle for this branch (init a new file).

## Parking

Users re-prioritise mid-cycle — sc-brainstorm waiting on answers is the common case — and without a state
for "paused on purpose" the operator tracks it by hand. Park from **any** non-terminal stage, on the user's
request:

1. **Stop in-process work.** Let stage subagents finish or stop them; they die with the session anyway, and
   a stopped one's output is not a result (§Resume reconcile).
2. **Settle review jobs.** Poll each `running` or `launching` `reviewJobs` entry once (a `launching` one with
   no id is resolved as sc-review's orphan rule says). A **live-tree** job (`snapshot: false`) holds the
   freeze for as long as it runs, and a parked branch may sit for days — so **refuse to park** while one is
   active: supersede or cancel it, or re-launch it on a snapshot and release the freeze, first. A
   snapshot-mode job reads a copy, not the branch, so it may stay running and be held.
3. **Record what is still live.** Name every still-`running`/`launching` job in `parked.holds.reviewJobs`,
   and set `holds.gitFreeze: true` if the freeze is still `active` (it can only be a snapshot-mode freeze
   mid-capture; a stale one is released here). A cycle must not park with a live job or an active freeze
   that `holds` does not name — an unrecorded hold is invisible to every other cycle's freeze scan.
4. Write `parked = { reason, resumeStage: <the stage being left>, at, holds }`, then `stage = "parked"`,
   and append a `parked` line to the gate log (§Gate log).

A held freeze stays binding while parked, for this cycle and for every other cycle's freeze scan — with one
release valve, because nobody may be around to release it: **another cycle may release a parked cycle's
freeze** once every held job is terminal or older than overlay `maxWaitMinutes`. It sets `releasedAt` and
`releasedBy: <its own branch>` in the parked file and touches nothing else there. Re-read that file
immediately before writing, and abort if its `stage` or `gitFreeze` changed since the check — the owner may
have resumed, and a release racing a resume frees a branch its owner is about to freeze again.

Parking is not a gate outcome: it records nothing in `gates`, and it **does not reset `loops`** — a pause is
not a fresh attempt, so the cap survives it.

## Resume reconcile

When a session ends, in-process subagents die and the state file outlives them, so the file can claim more
or less than the worktree shows. `/resume` and PREFLIGHT's resume path run this before continuing.

The **recorded stage** is `parked.resumeStage` when `stage` is `parked`, else `stage`. The reconcile
compares worktree evidence with it and with `gates`:

| evidence | mismatch it reports | effect |
|---|---|---|
| a tree-dependent gate (G5–G9) with any value — `pass`, `degrade`, `checklist`, `fail`, or a diff-dependent `n/a` such as `n/a: Tier S — <reason>` — whose `gateTrees[G]` is missing, or differs from the current tree identity outside the docs globs (§Tree identity). Only a config-based `n/a` (e.g. `n/a: no releaseSmoke config`) and, with `route.kind = "design-only"`, `n/a: route — design-only route` are exempt | the gate judged a different tree | clear the gate (clearing G9 also clears every `releaseSmoke` entry, `"n/a"` included — applicability depends on the diff); continue at its owner |
| populated `state.artifactDir` whose directory is missing on disk | missing artifacts | report and clear every gate whose evidence lives there regardless of recorded value (`pass`, `degrade`, `checklist`, `n/a` with evidence); clearing wins |
| absent `state.artifactDir` (before 0.3.38) | unknown artifact directory | record the directory stages actually used if found; else report |
| `state.epic.file` missing on disk | missing epic file | report and park; never recreate silently |
| stale `offEqualsBase[<flag>].tree` vs `gateTrees.G9` | stale OFF evidence | clear it and G9; never reuse |
| `owner` naming another agent, or a `dispatches` entry with `endedAt` null | who is alive (§cycle-ownership.md — Liveness); settled before this reconcile writes anything | the token in your brief → it is you; owner alive → stop, one owner per cycle; gone → take over and close the entry; unknown → ask |
| a non-null `checkpoint` | work cut off inside a stage | compare its files, locks and pids with the machine (§cycle-ownership.md — Checkpoint); never clears or passes a gate by itself |
| `pendingDecisions` on resume | owner answers pending or recorded | keep every entry as is |
| uncommitted or untracked files (`git status --porcelain`) | changes while the recorded stage is before `sc-tdd` | report only — tree-dependent gates are judged by the row above |
| commits since the base (`git log <base>..HEAD`) | code committed while the recorded stage is before `sc-tdd` (not on a design-only route, whose commits are design docs); a G4/G5 `pass` with no change at all | report; clear a pass that lost its evidence |
| test files in the diff vs the base | **tests exist but G4 not recorded** | continue at `sc-tdd`, which confirms Red (against the base if code is already there) before recording G4 |
| a recorded `pass` whose other evidence is gone — a missing artifact path, coverage report or test file, or a verified required source whose transcript path no longer exists | the gate and what vanished | clear the gate; reset that required source to `pending`; continue at its owner |
| a `qaEnv` with `restored` absent or not `true` | environment restore pending or mismatched | report and run restore with read-back before continuing; never clears a gate by itself |
| a `manualGate` entry `passed` or `waived` whose `tree` differs from the current tree in a file under its `covers` (all files when absent) | an outcome on a tree that has since changed | set it back to `pending` and write a `manual-gate` row; never clear the entry |
| a G5/G6 `pass` or `checklist` with a `testReports[G]` nature entry that is not `pass`, `n/a: <reason>` or (`checklist` only) `deferred: …`, a nature in `state.nature` with no entry, a `treeAfter` that differs from `gateTrees[G]`, a `"deferred: …"` string that does not name every suite of the nature or names one not in `baseline.unrunnableHere`, a `pass` with a `"deferred: …"` string entry or a non-empty `deferred` id list, or a `checklist` with neither (except a G6 whose `coverage` entry is `undetermined (ci-deferred)`) — while `testReports` exists; or with no `testReports` key at all | a pass on a stale, raced or missing test report; no key at all (a cycle started before 0.3.32 has none) | clear the gate and continue at `sc-implement`; only a wholly absent `testReports` key is report only |
| a gate recorded `pass` for a stage **after** the recorded stage (G8 `pass` while it reads `sc-tdd`) | a pass the pipeline could not have produced yet | clear the gate |
| subagents running when the session died — the recorded stage, `bakeOff` candidates without a `docPath`, `reviewJobs` still `running`/`launching`, a wave check whose barrier qualifies — `route.waveCheck` is `"run"`, a later wave exists, the `waveBarriers` entry is `tier` `L` and not superseded, and no `waveReviews` entry has that barrier's `tree` | their output is lost: partial files are evidence to inspect, not results | their stage is not done; a review job is polled, never relaunched (`/resume` step 6); a wave check is rerun — cheap and idempotent |

**Inference only ever lowers.** The reconcile may move the stage earlier and clear a `pass` (to `—`); it
never turns a `route` entry from `run` to `skip` (a missing `route` stays missing, §Shape); it
never records a `pass` and never continues later than the recorded stage, however finished the worktree
looks — a gate passes only when its stage produces the evidence. Continue from the earliest stage any row
points at.

**Debug entries survive the reconcile.** `debug` is never cleared or trimmed by a resume, whatever it
clears: the rejected entries survive a restart, so no disproved cause is retried by the next session or
agent. Entries are written from a finished report only, so none is ever
pending; a round that died without reporting left no entry, and its hypothesis is simply untested.

**Rulings survive the reconcile.** `rulings` is never cleared or trimmed by a resume, like `debug`:
entries remain audit history; reuse requires the tree and criteria snapshot checks above.

**A clear does not count against `loops`.** The cap also counts each decision-delta reopen round. A clear
means the evidence for a past attempt is gone, not that the work failed — counting it would let a
crashed session spend a cycle's retries.

Output, printed and appended to `reconcile`: `recordedStage`, `continueFrom`, each mismatch with its
evidence (path, sha, missing file), and the gates it `cleared` — or `no mismatches`. The gate log gets one
`cleared` line per cleared gate and one `resume` line (§Gate log).

Clearing G9 also clears `state.offEqualsBase`, for every result, including `fail` and `degrade`.

## Gate log

The state file says where a cycle **is**; nothing in it says how it got there, and G13 deletes it. A
reviewer, a hook or the user who wants to check that the cycle was actually followed needs a record that
survives the merge. That record is an **append-only gate log** in the host's state directory, beside the
state file: `<state dir>/<branch-slug>.log.md`, where the state dir is `.claude/ship-cycle/` on Claude Code
and `.codex/ship-cycle/` on Codex (§`${CLAUDE_PLUGIN_ROOT}/docs/runtime-adapters.md`; same slug, same
working directory, §The slug). The rest of this section writes the Claude path; read it as the host's.

**The state file stays authoritative.** The log is a history for humans, sc-ship's PR summary and
`/resume`'s explanation; no gate, loop count, reconcile row or stage choice is ever *decided* from it. When
the two disagree, the state file wins and the disagreement is reported — the log is not evidence for a
`pass` (§Resume reconcile: inference only lowers).

### Format

PREFLIGHT's init creates the file with a header line naming the exact `branch` and `goal` and a table
header; every transition after that appends **one row**:

```markdown
<!-- ship-cycle gate log · branch: feat/rate-limit · goal: add rate limiting to login -->
| at (UTC) | stage | gate | result | evidence |
|---|---|---|---|---|
| 2026-11-04T09:02:11Z | sc-brainstorm | — | enter | PREFLIGHT: size M, nature backend, risk auth |
| 2026-11-04T09:20:40Z | sc-brainstorm | G1 | pass | acceptance criteria: <artifact dir>/criteria.md |
| 2026-11-04T09:20:41Z | sc-brainstorm | route | confirmed | stages.sc-design: skip |
| 2026-11-04T09:21:05Z | sc-design | G2/G3 | n/a: route — config bump, nothing to design | — |
| 2026-11-04T10:02:13Z | sc-implement | G6 | fail (loop 1/3) | 2 new failures: RateLimitTest#burst |
| 2026-11-04T10:40:56Z | sc-implement | G6 | pass | coverage 84.2% ≥ floor 78.1 · tree 4b1e… |
| 2026-11-04T11:15:00Z | parked | — | parked | waiting on product for the limits · resume sc-review |
| 2026-11-05T08:00:12Z | sc-review | G8 | cleared | reconcile: tree changed since G8 |
```

- **at** — UTC ISO-8601 with `Z`, second precision.
- **stage** — the stage recorded in state when the line is written (one of §Stage values).
- **gate** — the gate id as the gate table writes it (`G7b`, `G2/G3`), `—` for a stage change, or `route`
  for a route-plan change (written by sc-brainstorm at G1, and by whoever grows or re-confirms the route —
  the orchestrator, a stage's "Route first" check, sc-tdd finding a contract), or `cross-artifact` for a run
  of the cross-artifact check (result `clear`, `blocked` or `n/a: <reason>`), or `manual-gate` for a
  pre-merge manual-gate item's outcome (result `pending`, `passed`, `failed (loop n/3)` or `waived`;
  evidence: the item's `id`).
- **result** — exactly the value written to `gates` (`pass`, `fail`, `degrade`, `checklist`, `skip`,
  `n/a: <reason>` with the reason verbatim), plus `(loop n/3)` on a `fail`; for a stage change `enter`,
  `parked`, `resume` or the terminal value; for a `route` row `confirmed`, `grew` or `reconfirmed`
  (evidence: the `state.route` keys it changed, e.g. `stages.sc-design: run · loop cap G8`, or for a
  routing change the `models.<k>` / `effort.<k>` keys); `cleared` for
  a reconcile clear; `deferred: <part>` for each manual-gate deferral as it is recorded.
- **post-hoc G4** — work adopted into a cycle after code already existed (§ship-cycle Entry triage, late
  entry) cannot show a Red that was never seen: the G4 row is `pass` with evidence
  `post-hoc: Red not observed before code · <tests or sha>`, and sc-ship's summary shows it as written.
- **red-skipped G4** (#157) — tests written first but the failing run not executed: the G4 row is `pass` with
  evidence `red-skipped: <reason>`; sc-ship's G11 claim map shows it automatically for the claims those tests
  cover, and the PR body carries the reason.
- **evidence** — a short pointer, never the evidence itself: a path, a test id, a tree id prefix, a job id,
  a CI link; `—` when there is none. A G2/G3 row written after a finished critic round names the round and
  its mode: `critic round <n> · delta|full · <k> open` (§sc-design — Repeated critic rounds).

<!-- gate-log-cell-escaping -->
**Cell escaping — one rule, applied exactly once, by whoever writes a cell from raw text:** first each
newline (CR, LF or CRLF) → one space, then cut to **200 characters** (a cut cell ends with `…`), **then**
`|` → `\|`. Cutting before escaping means a cut never splits a `\|`. The log writer applies it when it
appends a row, so a log cell is already escaped: sc-ship's Gate summary **copies log cells as they are**
and escapes only the cells it sources from `gates` itself (`log≠state` and `(no log row)` rows) —
escaping a log cell again would turn `\|` into `\\|`. Free text (an n/a reason, a parked reason, an
evidence pointer) is the only thing that can break a row; an unescaped `|` shifts every later column and a
newline ends the row early. "Verbatim" for a reason carried into a cell (G12's n/a reasons included)
means verbatim up to the cap.
<!-- /gate-log-cell-escaping -->

**Route rows** (gate `route`) are not a gate: the Gate summary and the reconcile skip them, and sc-ship
renders the latest one as a line under the summary table. **Cross-artifact rows** (gate `cross-artifact`,
one per run of the check — `${CLAUDE_PLUGIN_ROOT}/docs/cross-artifact-check.md`) are not a gate either and
are skipped the same way; the gate they feed reads `state.crossArtifact`. **Manual-gate rows** (gate `manual-gate`) are not a gate
either and are skipped the same way; the Manual gate line reads `state.manualGate`, and a failed item's
gate `fail` and G12 `fail` get their own rows after it (§sc-ship).

**Sub-check rows.** sc-ship's release checklist (overlay `releaseChecklist`) appends one row per item
with `gate` = `G12` and evidence `releaseChecklist.<id>: exit 0 · tree <prefix>`. These are sub-check rows,
not the G12 value: the Gate summary and the reconcile take the latest G12 row whose evidence does not
start with `releaseChecklist.`. A failing item sets `gates.G12 = fail` first, then appends its row.

### Who appends

**Whoever writes a gate value or a stage change appends its line in the same step** — the stage skill
setting `gates.<G>`, PREFLIGHT entering the first stage, a stage handing over to the next, the loop-back
that records a `fail`, parking (§Parking step 4), a resume (one `resume` line plus one `cleared` line per
gate the reconcile cleared), and a terminal `stage`. Write the state first, then the line: a crash between
the two leaves the log one row short, never ahead of the state. The one exception is G13 (§Lifetime).

**Do both with one call (#196)**: `node "${CLAUDE_PLUGIN_ROOT}/scripts/cycle-state.cjs" gate --state <state file> --gate G6
--result pass --tree <tree id> --evidence "<pointer>"`. It also has `clear`, `stage`, `route` and `check`; it counts the
loop of a `fail`, escapes the cells and refuses a bad value without writing anything. The script's header lists the
options. `fail` counts a loop on G1–G9 and is bare on G10–G13; `--loop keep` writes the stored count again (a manual-gate
item at the cap). By hand as above: parking, `manual-gate`, `cross-artifact`, `deferred:` and checklist rows, and
everything when there is no `node`. If `CLAUDE_PLUGIN_ROOT` is unset in your shell, write the plugin's path out.

**Never rewrite, reorder or delete a past line** — a cleared gate is a new `cleared` row, a retry is a new
row, a corrected mistake is a new row that says so. The log is the only place a cleared or retried pass is
still visible after the state moved on.

A cycle started before 0.3.7 has no log. Do not reconstruct one from the state; create the file at the next
transition with a first row `| <at> | <stage> | — | resume | log started mid-cycle (pre-0.3.7 state) |`.

### Lifetime, archive and git

The log sits in the state dir, which is gitignored run-state like the state file — never commit it (the PR
body's Gate summary is the committed, reviewable record). It is outside the tree identity for the same
reason the state file is (§Tree identity), so appending never invalidates a gate.

**Archiving** — the one procedure, used at G13 and at init:

1. Target dir: the **main checkout's** `<state dir>/archive/` — the main checkout is the first entry of
   `git worktree list`, because a cycle's worktree is removed with its live log inside it. Create it with
   `mkdir -p`.
2. Name: `<branch-slug>-<YYYY-MM-DD>.log.md`, the date in **UTC**. If that name exists, add `-2`, `-3`, … —
   an archive is never overwritten. The existence check and the move are not atomic; two archivers racing
   for one name is accepted, because only one cycle owns a slug at a time (§Collision guard).
3. **Move** the live log there (do not copy and leave it).

**At G13** sc-ship archives the log **before** it removes the worktree. G13's own outcome is then written
**only** to the archived copy — the final row goes to the archive *instead of* to the state file, because
the state file is deleted in the same step and nothing would read it.

**At init**, when PREFLIGHT replaces a state file — a fresh cycle on a branch whose previous file is
terminal, or a parked one the user chose to replace (§Resume and selection) — it archives any existing live
log for that slug first, then creates the new one. A new goal never appends to the previous goal's log;
the `goal` in the header is what tells the two apart in the archive.

The kit **never prunes** `archive/`; it lives until the user deletes it. The freeze scan and `/status`'s
cycle list read `*.json` only, so neither a live log nor an archive is ever mistaken for a cycle.

## Migration (PREFLIGHT-only, one-time)

A pre-0.3.5 file has no `gateTrees`, so on resume the reconcile clears its G5–G9 passes (evidence gone) and
those stages re-run. That is the price of not trusting a pass nobody can tie to a tree.

If the per-branch file is absent and a legacy bare `.claude/.ship-cycle-state.json` exists whose `branch`
**equals** the current branch, move it into the per-branch path: rewrite, then delete the bare file. If its
`branch` differs, ignore it — never read another branch's state.

## Per-role tiers

A stage whose roles span tiers (e.g. `sc-ship`: writer=low, verifier=high, git-master=mid) records its
**dominant** tier in `models`; the stage skill resolves the per-role exceptions from the same
`modelRouting.tierMap`. `effort` works the same way for work-kinds.

`models` also carries `review.security` — a flat key, sibling to `review`, absent unless overlay
`modelRouting.securityReviewModel` is set (§ship-cycle Stage 0.7).
