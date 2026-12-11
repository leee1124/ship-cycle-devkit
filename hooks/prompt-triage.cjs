#!/usr/bin/env node
// ship-cycle UserPromptSubmit hook — entry triage (#107). Opt-in: silent unless SHIP_CYCLE_AUTOSTART is on.
//
// When enabled, adds one fixed instruction to each prompt: classify the request before acting (code change
// that ships as a PR / design-only / question, research or writing) and say the decision in one line the
// user can override. It decides nothing itself.
//
// Contract:
//   * Never fail or stall the session: every path exits 0 (exitCode, no process.exit). stdin (the hook input JSON)
//     is read for at most STDIN_WAIT_MS and MAX_STDIN bytes; a huge or never-closed stdin cannot stall it.
//   * Nothing from the prompt, the repo or the environment is echoed: the output is a fixed ASCII string.
//   * Silent (#145) when the turn did not start from a request the user typed - a task notification, a
//     subagent handback, a cross-session message - or when a non-terminal cycle state file exists for the
//     current branch (this checkout only: a cycle whose state lives in another worktree is not seen). Only small local reads (stdin, HEAD, the state file); no network, no child process.
// Cost: registered for every plugin user, so node starts on each prompt even when disabled (~50-100 ms).
// Usage:  node prompt-triage.cjs [--host claude|codex]
//   claude (default): JSON {hookSpecificOutput:{hookEventName:"UserPromptSubmit",additionalContext}}
//   codex:            plain text
// Opt-in: SHIP_CYCLE_AUTOSTART=on (also 1 / true / yes / enabled). Anything else, or unset: silent.
"use strict";

const fs = require("fs");
const path = require("path");

const ON_VALUES = new Set(["on", "1", "true", "yes", "enabled"]);

// triage-text:begin
const TRIAGE_TEXT =
  "ship-cycle entry triage (SHIP_CYCLE_AUTOSTART): applies only to a new request typed by the user. If this turn is a " +
  "task notification, a subagent handback or a cross-session message, if a ship-cycle is already active on this " +
  "branch, or if this message answers a question you asked, continue without a new triage line. Otherwise, before acting, " +
  "classify the request - " +
  "(a) a code change that ships as a PR -> start a cycle with the ship-cycle-devkit:ship-cycle skill (PREFLIGHT); " +
  "(b) work that ends in a design document -> start a cycle and propose the design-only route at G1; " +
  "(c) one stage's job (review this branch, critique a design, parity audit) -> run that skill standalone; " +
  "(d) a question, research or writing task -> no cycle. " +
  "Handing code edits to a subagent is a code change too: triage before dispatching it. " +
  "State the result first, in one line the user can override: " +
  "'triage: <code change|design-only|one stage|question/research/writing> -> <cycle|standalone <skill>|no cycle> - <reason>'. " +
  "Never skip the cycle silently for a code change.";
// triage-text:end

const STDIN_WAIT_MS = 300;
const MAX_STDIN = 256 * 1024;
// Same stage skills as session-start.cjs STAGE_GATES (validate.py checks they agree). A parked cycle is NOT
// active here: triage must still fire so the model asks "resume or replace?". Terminal stages are not active.
const ACTIVE_STAGES = new Set(["sc-brainstorm", "sc-design", "sc-tdd", "sc-implement", "sc-review", "sc-qa",
  "sc-ship", "ship-cycle"]);
// A turn that is not a request the user typed is wholly one harness wrapper: it starts with one of these tags
// and ends with the matching closing tag. A user prompt that merely pastes such a tag plus text is still triaged.
const NON_USER_TURN = /^\s*<(task-notification|subagent[-_a-z]*|cross-session[-_a-z]*|teammate-message|system-notification)\b[^>]*>[\s\S]*<\/\1>\s*$/i;

function readHookInput(done) {
  const chunks = [];
  let size = 0;
  let finished = false;
  const finish = (value) => {
    if (finished) return;
    finished = true;
    try { process.stdin.pause(); process.stdin.destroy(); } catch (_) { /* nothing to do */ }
    done(value);
  };
  const timer = setTimeout(() => finish(null), STDIN_WAIT_MS);
  timer.unref();
  try {
    process.stdin.on("error", () => finish(null));
    process.stdin.on("end", () => finish(null));
    process.stdin.on("data", (c) => {
      size += c.length;
      if (size > MAX_STDIN) return finish(null);
      chunks.push(c);
      try {
        const v = JSON.parse(Buffer.concat(chunks).toString("utf8"));
        finish(v && typeof v === "object" && !Array.isArray(v) ? v : null);
      } catch (_) { /* incomplete: wait for more */ }
    });
  } catch (_) {
    finish(null);
  }
}

function smallFile(file, max) {
  try {
    const st = fs.statSync(file);
    return st.isFile() && st.size <= max ? fs.readFileSync(file, "utf8") : null;
  } catch (_) {
    return null;
  }
}

function activeCycle(start, hostDir) {
  // A non-terminal state file `<hostDir>/ship-cycle/<branch-slug>.json` for the branch checked out at `start`.
  let dir = path.resolve(start);
  for (let i = 0; i < 40; i++) {
    const git = path.join(dir, ".git");
    let st = null;
    try { st = fs.statSync(git); } catch (_) { st = null; }
    if (st) {
      let gitDir = git;
      if (st.isFile()) {
        const m = /^gitdir:\s*(.+?)\s*$/m.exec(smallFile(git, 4096) || "");
        if (!m) return false;
        gitDir = path.resolve(dir, m[1]);
      }
      const head = /^ref:\s*refs\/heads\/(.+)$/.exec((smallFile(path.join(gitDir, "HEAD"), 4096) || "").trim());
      if (!head) return false;
      const raw = smallFile(path.join(dir, hostDir, "ship-cycle", head[1].split("/").join("-") + ".json"), 1024 * 1024);
      if (raw === null) return false;
      const state = JSON.parse(raw);
      if (!state || typeof state !== "object" || Array.isArray(state)) return false;
      if (typeof state.branch === "string" && state.branch !== head[1]) return false;
      return ACTIVE_STAGES.has(String(state.stage || ""));
    }
    const parent = path.dirname(dir);
    if (parent === dir) return false;
    dir = parent;
  }
  return false;
}

function hookCwd(input) {
  // The stdin cwd only when it is an absolute, NUL-free, non-network path to a directory (as session-start.cjs).
  const cwd = input && typeof input.cwd === "string" ? input.cwd : "";
  try {
    if (cwd && !cwd.includes("\0") && path.isAbsolute(cwd) && !cwd.startsWith("\\\\") && !cwd.startsWith("//")
        && fs.statSync(cwd).isDirectory()) return cwd;
  } catch (_) { /* fall through */ }
  return process.cwd();
}

function shouldSkip(input, host) {
  try {
    if (input && typeof input.prompt === "string" && NON_USER_TURN.test(input.prompt)) return true;
    return activeCycle(hookCwd(input), host === "codex" ? ".codex" : ".claude");
  } catch (_) {
    return false;
  }
}

function emit(host) {
  let out = null;
  try {
    out = host === "codex"
      ? TRIAGE_TEXT + "\n"
      : JSON.stringify({ hookSpecificOutput: { hookEventName: "UserPromptSubmit", additionalContext: TRIAGE_TEXT } }) + "\n";
  } catch (_) {
    out = null;
  }
  process.stdout.on("error", () => {}); // a closed pipe must not turn into a failure
  if (out) {
    try { process.stdout.write(out); } catch (_) { /* nothing to do */ }
  }
}

function main() {
  process.exitCode = 0;
  let flag = "";
  try { flag = String(process.env.SHIP_CYCLE_AUTOSTART || "").trim().toLowerCase(); } catch (_) { flag = ""; }
  if (ON_VALUES.has(flag)) {
    const i = process.argv.indexOf("--host");
    const host = i >= 0 && process.argv[i + 1] === "codex" ? "codex" : "claude";
    readHookInput((input) => {
      if (!shouldSkip(input, host)) emit(host);
      // No explicit exit call: it can cut off an asynchronous stdout pipe before the write drains.
    });
  }
}

main();
