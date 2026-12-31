# Reviewing existing code with no diff

Read this when the request is to review or audit code that already exists (a whole repository, a module) and no
change is under review (#175). `sc-review` is written for a diff; this says what differs. It is not a cycle: no
state file, no gates, no PR. A review of a branch or a PR has a diff and uses `sc-review` as it is. Consumers
drifting from one contract is `sc-audit`.

## Before the lenses run

- **Fix the baseline**: repository, commit sha, date. Findings cite lines at that commit.
- **State the scope in one line and let the user change it**: the paths covered and the lenses (security, quality,
  performance, plus algorithm or designer when the paths call for them).
- Split a large scope by module and rank the modules by exposure (auth, money, user data, external input). Name
  what was not read. "Reviewed the repository" is false when part of it was skipped.

## Running it

- A lens gets paths and the baseline instead of a diff. Checks that need a diff or cycle state (plan alignment,
  confirmed decisions, removed guards) do not apply; the real-world-state and named anti-pattern checks do.
- The cold lens gets code only, without the README's claims about it.
- Critical and High findings are verified by a different agent, as in `sc-review`.

## Output: a findings list

Write one file outside the reviewed tree, or where the user asks: the baseline, the scope, what was not read, then
one row per finding — `F<n>`, severity, `path:line`, failure scenario, status `open`. The reply gives the totals by
severity. Change no code.

## When the review turns into fixes

**The first request to fix a finding is a code change: run entry triage (§sc-start).** Fix nothing
before that triage. If fixes were already made, that is a late entry (§sc-start — Entry triage).

- The findings list is the cycle's input. G1 names which `F<n>` this cycle fixes; record the path and those ids as
  `state.findings`.
- Recheck each chosen finding on the current base first; the baseline may be old.
- On the Simple path the note holds the path and the `F<n>` ids, and you mark them fixed after the merge, before the note is deleted.
- One cycle fixes findings that share an area or a verification. More than one PR → propose an epic or a stack.
- Once the merge is confirmed and before teardown, `sc-ship` sets each fixed finding to `fixed` with the PR link, so the next cycle does not report it again.

## Reporting what is still open (#176)

The list's other findings stay `open`. The PR body and the closing message give the totals (`found N · fixed here N ·
open N`); findings of this cycle's own review that were filed count as open. Each open one gets a line: severity, summary,
and its issue link, or for a listed finding outside this cycle the reason it waits. This does not replace the disposition
every finding of this cycle's own review needs at G12.

**An unfixed security finding is counted, not described**, in a PR or issue others can read. Its details go to the user, or
to the project's private reporting channel when the user says so.
