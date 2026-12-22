# Required sources

Part of the `ship-cycle` skill, kept here so that the skill stays short. Read it when the user or overlay `design.requiredSources` names a source the work must use.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
At G1, only the top-level orchestrator declares required sources, never a subagent.
Take them from the user's words or overlay `design.requiredSources`; record `state.requiredSources`.
The stage brief lists each source verbatim with its id.
Design docs consume sources at G2/G3; design deliverables (UI/visual outputs) consume them at G11.
Before judging the consuming gate, grep the stage agent's transcript for the skill invocation,
file read or URL fetch of `ref`; any run of that stage in this cycle counts.
Locate transcripts via `${CLAUDE_PLUGIN_ROOT}/docs/runtime-adapters.md`'s
host transcript row, including subagent files.
Use bounded `grep -n` on the tool name + ref for line numbers; never read whole lines (as in sc-retro).
The agent's own report ("I read X") is model output, never evidence.
`verified` requires both the tool-call record for `ref` and its successful result in the transcript.
Success means non-error content returned, or a skill invocation that loaded.
A failed, denied, empty or truncated-before-content result is `missing`.
Evidence cites the result line: `<transcript path>:<line>`.
Any `missing` source makes its consuming gate `undetermined`, never `pass`.
Re-dispatch the stage once naming the missing ids; count it as a loop of the consuming gate.
Use that gate's one cap rule; at the cap the user decides.
No transcript reachable (out-of-process agent or host without transcripts) → `unverifiable: <reason>`.
At G2/G3, park and ask the user; acceptance is in their own words (`by:"user"`), recorded in the gate log.
At G11, an unverifiable source becomes a pre-merge manual-gate item (`from:"G11"`).
Never mark a source `verified` without `evidence`.
This checks inputs were used; the cross-artifact check still checks agreement between artefacts.
