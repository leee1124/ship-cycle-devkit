# Owner decisions

Part of the `ship-cycle` skill. Read it when a gate would wait on an absent owner, when
`state.pendingDecisions` has an open entry or the owner answers one, at a loop cap, before changing a confirmed G1
decision or G3 design rule after its gate, or when `budget` is set.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
When a gate would wait on an absent owner, the orchestrator writes a `state.pendingDecisions[]` entry.
Record the question, options, default, artifact, askedAt and gate before proceeding; answers start null.
For owner agreement, the recorded default is the async exception; it cannot waive a failing check.

The gate may pass on that recorded default; all other gate conditions still apply and a failure wins.
Record `answer` only from the user's own turn, with `by: "user"` and `answeredAt`.
Equal to `default` closes the decision; different reopens sc-design for that decision only.
Changing a user-confirmed G1 decision or a G3 design rule after its gate (during implementation, review or a
fix round) auto-creates a `pendingDecisions` entry (`kind: "post-gate-change"`, `gate` G1 or G3, options = the
confirmed original and the proposed change, default = the confirmed original). The change is **not
implemented or kept** before the owner answers: the work continues on the original. An answer equal to
the default closes the entry; the proposed change as the answer reopens sc-design for that decision only
(the rule above). G8 cannot pass while such an entry is pending. Report it when raised, not afterwards (#150).
A loop-cap extension request is a pending decision: options `extend one round` / `stop`, default `stop`.
It also offers `reduce scope`, first after two rounds with new findings on one feature (convergence.md).
Its question states the round's estimated cost; an unanswered extension never authorizes another round.

Async mockup answers follow visual-check.md step 2, including its exception to prior `ownerPresent: false`.

## Budget routing

Only when overlay `budget` is set, show budget lines, the lens-merge map and the estimate at G1.
With no `budget`, G1 is unchanged. Cap-extension questions still state an estimate or `unknown`.

At PREFLIGHT copy overlay `budget` to `state.budget`; absent keys preserve today's behaviour.
Merge lenses over `maxLensAgents` as in sc-review; print the agent/checklist mapping at PREFLIGHT and G1.
No more than `maxConcurrentAgents` stage agents run at once: implementers, lenses and QA share this cap.
Queue excess agents; `env.maxConcurrentHeavy` remains the separate heavy-work limit (§heavy-work.md).
G1 routing shows estimated tokens per round for design and review from earlier cycles' cost readouts.
Without earlier cost data, show `unknown`, never invented; use the same estimate in cap-extension questions.
Per-stage token use comes from the host when exposed, else `unavailable` (§model-routing.md — Cost readout).
A later budget change appends a `route` log row; only raising a cap counts as cost growth.
