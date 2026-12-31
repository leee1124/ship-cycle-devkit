# External reviewer: launch, freeze, wait, fallback

Contents: Git-write freeze while a reader is on the live tree (fail-closed) ·
When the tree moves after the snapshot (#149) · When the external job never lands

Part of the `sc-review` skill, kept here so that the skill stays short. Read it when overlay `externalReviewers` is declared, a `reviewJobs` entry exists or `state.gitFreeze` is active.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
A nature's `reviews` entry of the form **`external:<name>`**, where `<name>` is declared in overlay
**`externalReviewers`**, adds that reviewer in **async mode**. The prefix is what keeps the core invariant
mechanical: an external reviewer **can never occupy a built-in lens's slot** (`combined` included), so declaring one called
`cold` cannot silently retire the in-session cold lens. The overlay supplies the commands (`launch`,
`status`, `fetch`, optional `notify` and `cancel`) because the kit stays docs-only and **never hard-codes a
vendor**. Absent the declaration every lens is in-session, as before. G8's async shape is *freeze →
snapshot → release → write-ahead → launch → poll → judge on completion*, not "spawn subagent, await
return":

1. **Freeze first, then snapshot.** Set `state.gitFreeze`
   `{ active: true, branch, since, reason: "<lens> snapshot", releaseOn: "snapshot" }` **before** capturing,
   then capture an **immutable** view of what the reviewer must read:
   `git diff <base>...<head> > <snapshot>`, a bundle/archive, or a detached worktree pinned to the head
   commit. The capture is the window that needs
   protecting: a concurrent `checkout`/`branch -f` *during* it doesn't hang anything — it silently produces
   a diff against the wrong base, which is worse, because a corrupted review input reads exactly like a
   clean one. Write the snapshot **and** the eventual `resultPath` to `state.artifactDir`.
   `state.artifactDir` and the epic dir must be outside the feature worktree and every per-stack worktree.
   In the main checkout both must be git-ignored (`git check-ignore -q`); else refuse and use the default.
2. **Release the freeze as soon as the snapshot exists — explicitly, recording `releasedAt` and `releasedBy: "self"` — before you
   launch.** The reviewer then reads something nobody will touch and the branch is free for the whole
   review. Prefer this always: it is the difference between "this branch is locked for forty minutes" and
   "this branch is locked while a diff is written".
3. **Write ahead, then launch.** Append `{ id: null, agent, lens, status: "launching", startedAt, snapshot,
   resultPath }` to `state.reviewJobs` **before** running the launch command, then fill in the `id` it
   prints. A job that is running but unrecorded is invisible to `/status`, to `/resume` and to the freeze
   rule — and the window where that is true is precisely between the launch and the write, so close it by
   writing first. A `launching` entry `/resume` finds with no id is an **orphan**: try the reviewer's
   `status`/list command, and if it cannot be identified record `failed` with that reason rather than
   leaving it.
   **Record its processes (#169).** A reviewer's broker can outlive its job and stay bound to the worktree. List the
   processes whose working directory or command line names this worktree or snapshot before the launch and again
   once the job runs; put the new ones that belong to the reviewer in the entry's `processes` (`pid`, `startedAt`
   as the OS reports it, `cwd`, `command`), and refresh the list when the job ends. Also record a broker or daemon
   that was already running and serves this job, with `shared: true`.
4. **Poll on the reviewer's cadence; don't stall the pipeline.** The in-session lenses run **in parallel
   with** the external job. The foreign reviewer is an *additional* lens, **never a replacement**: G8 still
   requires every effective in-session lens.
5. **Judge it like any other lens.** Fetch the result and apply the same severity discipline, refutation
   pass and **triage rubric** (§Triage) — an external finding is a finding. Then set the job's `status` to
   `complete` with an `endedAt`, and record where its output landed.

**Completion is surfaced, not remembered.** `/status` prints every `state.reviewJobs` entry with its status
and age; a reviewer may declare an optional `notify` command the poll loop runs on the transition to a
terminal state. No vendor lock-in either way — the `/status` line suffices on its own.

### Git-write freeze while a reader is on the live tree (fail-closed)
An out-of-process reviewer reads your branch or worktree from **outside this session**. A `git commit`,
`branch -f`, `checkout`, `rebase` or worktree removal **while it reads** can hang the reader indefinitely —
a ~1-hour hang has been observed in the field, with no error and no progress.

- **Snapshot mode (the default) holds the freeze only across the capture**, per steps 1–2. Release it the
  moment the snapshot exists and record `releasedAt`; an `active` freeze whose `releaseOn` is `snapshot`
  once that snapshot exists is a **stale freeze**, not a live one.
- **Without a snapshot** — a reviewer that insists on the live tree (`snapshot: false`) — the freeze holds
  until the job reaches a terminal status, and every stage that touches the tree or the branch
  (`sc-implement`'s **edits** and worktree moves, `sc-ship`'s commit/push and **G13 teardown**, PREFLIGHT's
  leftover-worktree recovery) **must check `state.gitFreeze.active` first and wait**. Not "just this one
  commit": the hang is caused by exactly one badly-timed write.
- **Never delete a worktree recorded as a `reviewJobs[].snapshot`.** A detached snapshot worktree is not
  this cycle's feature worktree and is not yours to prune — and `git worktree prune` is repo-scoped, so it
  reaches other cycles' snapshots too.
- This is an **operational floor, not dialable ceremony** (§ship-cycle → Tier S path → the bright line). It
  is not reduced on Tier S, and a frozen branch is never a licence to skip the write — it is an instruction
  to **wait, or to snapshot and release**.

### When the tree moves after the snapshot (#149)
If the head tree changes after the snapshot for a reason unrelated to the review's findings (an unrelated
gate-list fix, a docs edit), the reviewer's input is stale in part. Choose, and record the choice on the
`reviewJobs` entry (`treeMoved: "supersede" | "keep"`, with the new tree id and a one-line reason):
(a) **supersede and relaunch** on a fresh snapshot, when the change touches what the reviewer reads closely; or
(b) **keep** the running job and treat "changes since snapshot" as a separate delta checked at adjudication:
every finding is checked against the current worktree, and one already fixed there is dispositioned
`fixed-here` with the commit. The reviewer prompt always says: "for code changed after the snapshot, judge
against the worktree, not the supplied diff alone."

### When the external job never lands
Overlay `maxWaitMinutes` bounds the wait. A job that exceeds it, errors, or returns nothing is recorded
`status: "timeout"` / `"failed"` **with its id, an `endedAt`, and the evidence** — never silently dropped:
- **A terminal status is a claim that needs evidence, exactly like a baseline quarantine.** `timeout`
  requires `endedAt` with `endedAt − startedAt ≥ maxWaitMinutes`; `failed` requires the reviewer's **own**
  error output recorded at `resultPath`. **A `timeout` recorded minutes after `startedAt` is not a timeout,
  it is a skipped review** — a finding, not a deferral. The wait *is* the whole cost of this lens, and the
  party that benefits from declaring it over is the one certifying it; the elapsed time is the one piece of
  evidence that costs what the review costs.
- **Auth failure and refusal are their own states (#147).** `auth-failed` (401, expired or stale login) and
  `refused` (the reviewer declined on content) are job statuses beside `timeout`/`failed`; each needs the
  reviewer's own output at `resultPath` and is a deferral like them. Before retrying an auth failure
  restart the reviewer's stale broker/daemon (one started before the login holds old credentials) — unless another
  cycle shares it (§sc-ship — Leave anything shared running): then ask the user — then
  re-check login status, then retry once. On a content refusal retry once with business-correctness wording
  (what the change must do and which invariants must hold) and keep the security lenses in a **separate
  prompt** that avoids attack vocabulary (no exploit/injection phrasing; ask whether the code checks
  ownership and validates input). If the job still ends `auth-failed`/`refused`/`timeout`/`failed`, run the
  reviewer's `fallback` (overlay `externalReviewers.<name>.fallback`) and record the substitution in the review
  file and the PR body. Never decide ad hoc, and never skip the in-session set.
- **The in-session lenses still gate G8.** The external reviewer was always an addition; its absence never
  lowers "0 Critical/High after verification" and never excuses skipping an effective lens.
- **The absence is named, with its elapsed wait.** A declared external review that did not complete is a
  **deferral**: record it and carry it to the **pre-merge manual gate** (§sc-ship G12) with
  `startedAt → endedAt`, exactly as an unrunnable-here suite or a `gates.G7b: checklist` item is carried, so
  a review that was never actually waited for is visible as such. "The external reviewer timed out" must
  never become the standard way to ship without one, and what stops that is making both its absence **and
  its duration** visible on the PR.
- **A job whose subject is about to change is superseded, not waited out.** When G8 routes back to
  `sc-implement` on in-session findings, the in-flight external job is reviewing a diff that will not
  survive. Record `status: "superseded"` with `endedAt` and the reason, run the reviewer's optional
  `cancel` command if it declares one, **release the freeze**, and re-launch against the fixed head when
  review resumes. A superseded job is **not** a deferral and does not go on the manual gate — it was
  replaced, not skipped. Waiting out `maxWaitMinutes` on a diff you are already rewriting is never right.
- Re-launching counts against G8's loop cap like any other re-review, and **releases the freeze first**.
