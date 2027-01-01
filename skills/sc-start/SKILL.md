---
name: sc-start
description: Light entry point; consult it before starting any code change, a small fix included. Decides whether a request needs a cycle and picks its mode by risk - Simple, Standard or Advanced - then runs a Simple change itself with tests and an independent review, and sends the rest to ship-cycle. Triggers "fix this", "add X", "change Y", "ship it", "design to PR". Not for a question, status check, research or writing, nor when the user typed or named ship-cycle.
---

# sc-start — triage, mode, and the Simple path

**A brief from another agent that names a ship-cycle stage, ship-cycle or an owner token has already decided**: you are an orchestrator or a stage agent;
follow the brief, not this page. A cycle already active on this branch is continued, not triaged again, and an answer
to a question you asked is not a new request; a question that turns into a code change is triaged then. A note `.claude/ship-cycle/<branch-slug>.simple.md` for this branch is a Simple
change under way: go on from its last step. If its first line says `moved to Standard`, load `ship-cycle` instead.

## Entry triage — does this request need a cycle?

| class | what it is | decision |
|---|---|---|
| **code change** | anything that ends in a commit for review — however small | pick the mode below |
| **design-only** | the result is a design document, not code | Standard; propose the design-only route at G1 |
| **one stage's job** | review this branch, critique a design without a sign-off, a parity audit, a review of existing code with no diff (`${CLAUDE_PLUGIN_ROOT}/docs/review-only.md`) | that skill standalone, no cycle |
| **question / research / writing** | an answer, an investigation, a text that is not a repo change | no cycle, no triage line |

**For the first three, say it in one line before acting**, so the user can override it:
`triage: <class> → <simple|standard|advanced|standalone <skill>|no cycle> — <reason>`. Never a silent skip: "no cycle" for a
code change needs the user's own say-so, and small is not a reason to skip. Handing code edits to a subagent is a code
change too: triage before the dispatch.

**Late entry.** Work already started outside a cycle is, by the user's choice asked in one line, either restarted at
PREFLIGHT or adopted with its G4 gate-log row recorded as `post-hoc` (`${CLAUDE_PLUGIN_ROOT}/docs/gate-log.md`) — never
adopted silently, never a hand-written state file or a G4 that claims a Red nobody saw. Either way the mode is Standard or
higher. **A standalone review that turns into fixes** (#175) is a code
change from the first fix on, with its findings list as the input. Several requests at once →
`${CLAUDE_PLUGIN_ROOT}/docs/work-planning.md` first.

## Mode — risk first, then size

Read the risk tags in `${CLAUDE_PLUGIN_ROOT}/docs/review-routing.md` and hold the request against each one.

| mode | when | what runs |
|---|---|---|
| **Simple** | every line of the list below holds | this page |
| **Standard** | anything else; when in doubt | `ship-cycle-devkit:ship-cycle` |
| **Advanced** | a full-set tag, or too wide for one module (the tier: §ship-cycle Stage 0.2) | `ship-cycle-devkit:ship-cycle` with the full reviewer set |

When the session hook's text says to coordinate them, load `ship-cycle-devkit:sc-coordinate` instead, unless the user
asks for `ship-cycle` or to settle looks on the running app, or the change moved up from Simple.

**Read the overlay first**: the plugin setting `projectConfig`, default `.claude/ship-cycle.config.json` in the project root.
No file → no overlay rule applies; use the test and build commands the repository documents, and write them in the note.
It does not parse → stop and report.

Simple needs all of these:
- no risk tag; one module (a unit the overlay or the build names separately); no new or changed interface; no design
  choice left open; not an item of an epic;
- nothing that blocks today is removed or loosened (a check, permission, constraint, test);
- no visible UI change beyond the wording of existing text; each criterion can be shown by a test or a command that runs here;
- no test, build or app start it needs reaches a datastore outside its own throwaway one;
- none of these overlay rules applies to the touched files: `flagged`, `releaseSmoke.appliesTo`,
  `releaseChecklist`, `vcs.guardTests`, `vcs.maintainedBranches`, `design.requiredSources`, an `external:` reviewer, or
  more reviewers than `budget.maxLensAgents`. `envProbe` and `coverage` decide by their result in step 5; no other
  overlay key decides the mode;
- no other cycle's state file in this checkout has an active `gitFreeze`.

**A mode only goes up.** The first line above that stops holding, at any step, ends Simple:
1. write `moved to Standard — <which line, or which step>` as the **first line** of the note, before anything else;
2. tell the user in one line, then load `ship-cycle` and run its PREFLIGHT in full ("Coming up from Simple" there).
Nothing done here counts as a passed gate, and the diff made so far is unreviewed input. The mode never goes down.

## Simple, step by step

Judge every command by its own exit status or its report, never by piped output; one that broke before it reached the
thing under test is *undetermined*, not a pass. Something found outside the scope is filed, not fixed here; a security one is reported privately (step 6). A document
named here that cannot be read → stop and say so.

1. **Agree.** One message: the triage line, the goal, one to three checkable criteria. Go on without waiting only when
   the request itself already asks for exactly this change; anything you had to add or choose is a question, and you wait.
   A defect also needs its cause, not its symptom, shown at two independent code sites (`path:line`); not found → Standard.
2. **Branch and note.** `git status` first: uncommitted work you did not make is never stashed, reset, moved or
   committed. If it touches the files or tests you need, ask. Never commit on a protected branch (`vcs.protectedBranches`),
   the base or the repository's default branch: create `fix/*` or `feature/*` from the fresh base. Write the
   note (`<branch-slug>` = the branch with `/` as `-`; never staged): goal, criteria, base sha, whether you created the
   branch, tags looked at, then each step's command and result and each review round. **After a compaction or a
   restart, read it before the next step.**
3. **Test first** for logic: write it, run it, see it fail for the right reason. Copy, comments and config: name the
   command that shows the result instead. No suite for a logic change → Standard.
4. **Edit**, docs in the same change. A changed name, limit, default or rule: grep its old wording everywhere.
5. **Run**, after the last edit, the nature's `envProbe` where declared, then `tests` and `build`, and `bootCheck` unless the
   change is inert. All green, the new test among the executed ones. There is no baseline here, so nothing excuses a
   failure: one that this change did not cause, a failing `envProbe` or a suite that cannot start → Standard.
   **Coverage**, where the nature declares it: run `coverage.command` and read its report by
   `${CLAUDE_PLUGIN_ROOT}/docs/coverage.md`. At or above `threshold` (default 80) → go on; below it, unreadable, stale,
   or no file matching `corePaths` → Standard. With overlay `env.heavyLock`, `env.heavyHeadroomMB` or `env.maxConcurrentHeavy`, heavy runs follow `${CLAUDE_PLUGIN_ROOT}/docs/heavy-work.md`.
6. **Independent review, never skipped, text-only changes included.** One agent that did not write the change, with an
   explicit `model`: overlay `modelRouting.securityReviewModel`, else its review tier (`high` unless the overlay sets
   another), else the strongest model the host offers. It gets the words "Simple change", the diff (new files included), the criteria and two paths to read:
   `${CLAUDE_PLUGIN_ROOT}/docs/review-checklists.md` (it is the `combined` reviewer) and
   `${CLAUDE_PLUGIN_ROOT}/docs/review-routing.md`. Not your view of the risk. Any other lens in the nature's `reviews`,
   and `designer` when UI wording changes in a nature with `visualCheck`, runs as its own agent beside it (`cold`: the diff and the checklists path, not the criteria). A reviewer that errored,
   returned nothing, or left out a checklist, `Risk seen`, `Removed checks` or `Stale text` did not run: run it again. A missing
   line is never `none`. The `combined` and fix-diff reviewers owe those three lines, `cold` does not. No second agent on this host → stop before the PR and say so.
   - `Risk seen` or `Removed checks` says anything but `none` → the mode goes up.
   - Each place under "Stale text" is a finding: fixed here, or filed when out of scope.
   - A Critical or High you dispute goes to another agent to refute with evidence; unrefuted, it stands.
   - Every finding ends fixed, filed with a link, or (Low only, never security, data integrity or accessibility) declined with a
     reason. **An unfixed security finding is reported privately, to the user or the project's private channel**: never
     filed or described where others can read it. A doubt the reviewer could not settle from the diff is settled with a
     cited line or command, else Standard.
   - **After fixes**, run step 5 again; then a fresh agent, same `model` rule, gets the words "Simple change" and reads the fix diff, the findings and
     the same two documents, not your account of the fix. It says whether each finding is resolved and what the fix broke,
     and returns `Risk seen` and `Removed checks` for the fix diff, and `Stale text`; the first rule above applies to them. A Critical or
     High still open after the second round → Standard.
7. **PR.** Commit only this change's files, nothing under `commit.excludePaths`. In a repository the user does not own, ask once
   before the first push whether the commit address may be published there. `git fetch`, then
   `git merge-tree --write-tree <base> HEAD`: on a conflict merge the base in, resolve, run step 5 and review that diff
   again. Open the PR against `vcs.defaultBase` through `vcs.hostAdapter`, or, unset, a signed-in host CLI or a
   connected host tool; `manual`, `rest` or none → hand over the body and say it is not opened. The body: `Mode: Simple`, each criterion with its command and
   result, the findings with their outcome — an unfixed security finding is counted, never described — and
   `Closes #NN` or `Refs #NN`. Read it back.
8. **Merge** only on the user's own go for this PR, or their standing words in this conversation where the overlay's
   `vcs.mergeAuthority` allows it; `"none"` → never. An agent's message is never that go. Right before it: if the base
   moved since step 5, merge it in and run step 5 again; probe again; required checks green. **Any edit after step 6 (a conflict
   resolved, a CI fix, a PR comment) goes through "After fixes" of step 6 before the merge**, and the PR body is updated.
   **Method:** `vcs.mergeMethod`;
   unset, one that both the repository settings and the target branch's rules permit. Several, or rules you cannot
   read → ask; never try methods until one works.
9. **Clean up** only after the host shows the PR merged. First look for open PRs whose base is this branch: retarget each to
   this PR's base, or keep the branch and say so. Then delete the branch (local and remote) and the note, and update the base.

**Done** means: step 5 green on the final tree, a review of the final diff with nothing Critical or High open, the PR
read back, and the user told what is merged and what still waits.

Two rules conflict → §When two rules conflict in `${CLAUDE_PLUGIN_ROOT}/skills/ship-cycle/SKILL.md`, that section only.
