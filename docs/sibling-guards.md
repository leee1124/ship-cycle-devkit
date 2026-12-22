# Sibling guard check

Part of the `ship-cycle` skill, kept here so that the skill stays short. Read it when running the sibling guard check: at PREFLIGHT, before G8, at G12 and right before merge. `HEAD`, the gates and the state fields are the cycle's own.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
   Guard files come from overlay `vcs.guardTests` (`[{ match, covers }]`); absent, they are snapshot/golden globs
   (`**/__snapshots__/**`, `**/*.snap`, `**/goldens/**`) and files named `*ratchet*` or `*allowlist*`,
   covering the paths of the guard file's own changeNature. Run it here, on entering sc-review (before G8)
   and again at G12; append one `state.siblingGuards[]` entry per run. G8 cannot pass while a merged
   overlapping sibling is not in HEAD's history: rebase first; the new tree re-runs G5–G7 through
   `gateTrees`; an open overlapping sibling needs a recorded `reason` and a PR-body warning (merge order).
   G12 always re-runs: a sibling merged since the G8 check with an overlap fails G12 (its existing merge
   base + resolve + re-verify). Host adapter not `ok`, or `manual` → `outcome: "unchecked: host <status>"`,
   a pre-merge manual-gate item at G12, never `none`; a rebase is not a failure and adds no `loops`
   increment, and a red after it loops under its own gate. A check counts for its gate only at that gate on
   the current `baseSha`. It complements sc-ship's textual sibling probe and does not replace it.
   A check is `checked` only after the adapter enumerates open PRs, PRs merged after the merge-base,
   and each PR’s changed files completely (all pages).
   Missing operations, a failed query, or incomplete/paginated-but-unfinished results
   produce `unchecked: <reason>`, even when `state.env.host.status` is `ok`.
   Store that result at check level, even with no siblings. An unchecked G12 or pre-merge recheck
   puts a pre-merge manual-gate item
   from `"G12"`, `closableBy: "agent"`: "check sibling guard tests".
   Sibling-guard origins derive `closableBy: "agent"` unconditionally; enumeration is required for `passed`.
   It is `passed` only by a later `siblingGuards` entry with check-level `outcome: "checked"`
   on the current `baseSha` and no unresolved overlap. The agent records that entry (`at`, `baseSha`),
   command, exit code and capture, with the usual `manual-gate` gate-log row (§sc-ship).
   If the host can never enumerate, the user may set it to `waived`
   naming the id in their own words. Refresh this item at G12 and the pre-merge recheck.
   Re-run the check right before merge, including a resume continuing at or before merge;
   a new merged overlap fails G12 under the same rule above.
