# Release checklist

Part of the `sc-ship` skill, kept here so that the skill stays short. Read it when the overlay declares `releaseChecklist`.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
- **Release checklist (overlay `releaseChecklist`).** Release steps tracked in someone's head get skipped
  on the one PR that needs them (version bump, signing-key registration, release notes, backend-first
  deploy order, symbol-map upload). Not releaseSmoke (G9: does the release artifact run); this is
  bookkeeping. Absent field or no match = no-op.
  - **Select** before writing the PR body, from the **final diff**, with the same glob rules as
    `changeNature.match`. Every `when` key given must hold: `changeNature` names the diff touches, `paths`
    any changed path, `release: true` the PR's actual base (as created or read from the host) equals
    `vcs.releaseBranch` (unset: never matches; PREFLIGHT notes it).
  - **Read the list from the base branch** (`git show origin/<base>:<overlay path>`, after a fresh fetch;
    never a local branch) when the overlay is tracked: a PR that edits its own checklist must not be able
    to delete the item that would fail it. If the base lacks the overlay file or the field, the base list
    is empty: every matching head item goes on the pre-merge manual gate as "new checklist item, not yet
    enforced" (machine items may still run); never fall back silently to the head list. If the diff
    edits `releaseChecklist`, list that edit on the pre-merge manual gate. The fields that decide whether
    an item matches — `vcs.releaseBranch` and the `changeNature` definitions — come from the same base
    overlay, and a diff edit to them goes on the manual gate too; otherwise a PR could escape an item
    by narrowing a glob instead of deleting it. A gitignored local overlay cannot be read from the base;
    its owner edits it outside the cycle.
  - **Machine item** (no `manual`): run `check` before push, alongside the merge-tree probe; judge by
    `evidence`. On a failure set `gates.G12 = fail` first, then append the row with the loop count; never
    waived, only fixed or removed by the overlay's owner.
  - **`undetermined`**: the check errored before reaching what it checks (binary missing, needs network
    or credentials). It never passes: list it on the pre-merge manual gate with the command and the
    reason, else G12 fails. Its logged result is `undetermined`, then `deferred: <id>` once on the gate.
  - **Manual item** (`manual: true`): never run by the agent; list it under **"Pre-merge manual gate"**
    with its `id`, `check` and the `evidence` that closes it ("reviewer confirms …", never the value), and
    log `deferred: <id>`. G12 counts it as satisfied **only** when listed, like a `degrade` G9.
  - **Gate log**: one sub-check row per item (`gate=G12`, evidence `releaseChecklist.<id>: exit 0 ·
    tree <prefix>`; §`${CLAUDE_PLUGIN_ROOT}/docs/state-file.md` — Gate log). **Record only** exit status,
    file path and tree id in the log and PR body, never stdout/stderr or key/hash values.
  - **Right before merge**, re-select and re-run the machine items if the tree or base changed since they
    ran (the logged tree id mismatching is stale), and re-verify the manual items are still listed in
    the body.
  - A matched item the PR neither ran nor listed fails G12 (a silent skip is what this exists to stop).
