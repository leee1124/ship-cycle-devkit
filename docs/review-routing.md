# Review routing — which reviewers run

Read it at PREFLIGHT (§ship-cycle Stage 0.6), for the G1 route and when sc-review starts. Risk picks the reviewers.
With no cycle (a standalone branch review), judge size and tags from the diff.

## Risk tags

`state.risk` holds these tags. Set every one the change touches: from the request at PREFLIGHT, and again from the
real diff when sc-review starts. Unsure → set it. A tag this table does not know counts as full set.

<!-- risk-tags -->
| tag | the change touches | on Tier S and M |
|---|---|---|
| `auth` | a permission, ownership or session check, login, tokens; a removed or loosened guard; a new entry point (endpoint, job, handler) or data access that needs a check and may lack one | + `security` |
| `personal-data` | a secret, or data about people: read, stored, returned, cached, exported or logged | + `security` |
| `outside-input` | parsing files, messages, URLs or payloads from outside | + `algorithm`; + `security` when user input is used to build a query, command, path, markup, outgoing URL or deserialized object |
| `calculation` | non-trivial logic: formulas, rounding, time, ordering, state machines | + `algorithm` |
| `concurrency` | concurrent writers, idempotency, a retried or repeated request, a reused key | + `security`, + `algorithm` |
| `delivery` | a dependency or lockfile, build, CI or release config; caching; an outbound side effect (mail, push, webhook, third-party write) | + `security` |
| `migration` | schema, persisted shape, backfill, a bulk or irreversible data change; an overwrite, sync or delete path that can lose data | full set |
| `money` | prices, payments, refunds, balances, paid access, a bulk charge | full set |
| `contract` | an existing API, event, file format or setting that a consumer outside this diff reads | full set |
| `authz-design` | a new or changed permission model, role or way to establish identity | full set |
<!-- /risk-tags -->

`migration` and `authz-design` also make the change Tier L; the tier is defined in §ship-cycle Stage 0.2.

## Reviewer sets

- **`combined`**, the default on Tier S and M: one agent that gets the criteria, §Every review checks, the
  `security`, `quality`, `performance` and `algorithm` checklists and the tag table, never `state.risk` or the
  author's account of risk. It fills the `quality` slot, so an overlay `quality` is this agent.
- **Added lenses**, separate agents beside it: the table's, every other `reviews` entry of the current natures, the
  user's choice, and `designer` on a UI nature. `combined` keeps its four checklists all the same.
- **Full set**, on Tier L or a full-set tag: `security`, `quality`, `performance`, `algorithm` and `cold`, each its
  own agent, plus the added lenses. It replaces `combined`, which is growth.
- **`cold`** runs in the full set, or when the overlay or the user names it. The delta pass stays blind on every tier.

Every reviewer runs at the review stage's documented tier, never lowered for Tier S. An overlay that sets a lower
review tier is the user's setting: keep it and say so on the G1 review row.

The combined reviewer:

- runs on `models["review.security"]` when that is set;
- names each of its four checklists as done; one missing or declined counts as not run;
- ends with `Risk seen: <tags | none>`. A tag missing from `state.risk` is added, a basis rise
  (`${CLAUDE_PLUGIN_ROOT}/docs/route-changes.md`), and its lenses run on the whole diff in the same round, before G8
  is judged; that counts no loop;
- where no `cold` runs, takes its duties: "OFF path unchanged?" on a flagged nature, and `unverifiable-from-diff[]`
  items. It gets `state.reviewFocus` after its findings are frozen, opens each pin and records `verify`.

**A cycle whose `kitVersion` is below 0.3.58 or absent** runs as confirmed, under the old floor: `route.lenses`,
plus `security`, one lens matched to the nature and, on a non-trivial change, `cold`, plus the overlay's. A tag of
this table still adds its lenses; a risk string it does not know adds nothing, and a tag that only renames a risk
already in `basis.risk` is no basis rise.

Why these sets, with the measured limits: `evals/baselines/review-setups.md` in the kit's repository (#205).
