#!/usr/bin/env node
// ship-cycle guard (#203): PreToolUse hook for the rules that have no exceptions and can be checked mechanically.
// Opt-in: silent unless SHIP_CYCLE_GUARD is on, and only while a non-terminal cycle exists in this checkout or a
// linked worktree. It denies
//   1. `git commit` on a protected or maintained branch (core rule 4);
//   2. an agent spawned without an explicit `model` while this branch's cycle runs (core rule 6; forks exempt);
//   3. a git command that moves the branch or the worktree while the cycle's `gitFreeze` is active;
//   4. `git stash` in a linked worktree (all worktrees share one stash).
//
// A guardrail, not a boundary: it reads the command text, so an alias, a script or `bash -c` gets past it. Anything it
// cannot read it lets through (fail-open), and it exits 0 on every path. No network, no child process; a denial prints
// fixed text plus, at most, a branch name that matches BRANCH_RE.
"use strict";

const fs = require("fs");
const path = require("path");

const ON_VALUES = new Set(["on", "1", "true", "yes", "enabled"]);
const TERMINAL = new Set(["complete", "failed", "cancelled"]);
const DEFAULT_PROTECTED = ["main", "master", "dev"];
const FROZEN = new Set(["commit", "merge", "rebase", "reset", "checkout", "switch", "cherry-pick", "revert", "pull", "am",
  "stash", "restore", "clean"]);
const STASH_READS = new Set(["list", "show"]);
const SPAWN_TOOLS = new Set(["Task", "Agent"]);
const BRANCH_RE = /^[A-Za-z0-9._/-]{1,80}$/;
const MAX_STDIN = 4 * 1024 * 1024;
const MAX_WORKTREES = 32;

function smallFile(file, max = 1024 * 1024) {
  try {
    const st = fs.statSync(file);
    return st.isFile() && st.size <= max ? fs.readFileSync(file, "utf8") : null;
  } catch (_) {
    return null;
  }
}

function json(text) {
  try {
    const value = JSON.parse(text);
    return value && typeof value === "object" && !Array.isArray(value) ? value : null;
  } catch (_) {
    return null;
  }
}

const isNetworkPath = (p) => /^[\\/]{2}/.test(p);

// The checkout holding `start`: { top, gitDir, commonDir, linked, branch }, or null.
function checkoutAt(start) {
  if (!path.isAbsolute(start) || isNetworkPath(start)) return null;
  for (let dir = path.resolve(start), i = 0; i < 64; i++) {
    const git = path.join(dir, ".git");
    if (fs.existsSync(git)) return describe(dir, git);
    const parent = path.dirname(dir);
    if (parent === dir) return null;
    dir = parent;
  }
  return null;
}

function describe(top, git) {
  const link = /^gitdir:\s*(.+?)\s*$/m.exec(smallFile(git, 4096) || "");
  if (link && isNetworkPath(link[1])) return null;
  const gitDir = link ? path.resolve(top, link[1]) : git;
  const common = (smallFile(path.join(gitDir, "commondir"), 4096) || "").trim();
  const head = /^ref:\s*refs\/heads\/(.+)$/.exec((smallFile(path.join(gitDir, "HEAD"), 4096) || "").trim());
  return { top, gitDir, commonDir: common ? path.resolve(gitDir, common) : gitDir, linked: Boolean(common),
    branch: head ? head[1] : null };
}

function cyclesIn(top) {
  const dir = path.join(top, ".claude", "ship-cycle");
  let names = [];
  try { names = fs.readdirSync(dir).filter((n) => n.endsWith(".json")).slice(0, 64); } catch (_) { return []; }
  return names.map((n) => json(smallFile(path.join(dir, n))))
    .filter((s) => s && typeof s.stage === "string" && !TERMINAL.has(s.stage));
}

// Every checkout of the repo: the main one, then the linked worktrees.
function checkoutTops(checkout) {
  const tops = [checkout.top, path.dirname(checkout.commonDir)];
  try {
    for (const name of fs.readdirSync(path.join(checkout.commonDir, "worktrees")).slice(0, MAX_WORKTREES)) {
      const git = (smallFile(path.join(checkout.commonDir, "worktrees", name, "gitdir"), 4096) || "").trim();
      if (git && !isNetworkPath(git)) tops.push(path.dirname(path.resolve(checkout.commonDir, "worktrees", name, git)));
    }
  } catch (_) { /* no linked worktrees */ }
  return [...new Set(tops)];
}

function protectedBranches(checkout) {
  for (const top of [checkout.top, path.dirname(checkout.commonDir)]) {
    const overlay = json(smallFile(path.join(top, ".claude", "ship-cycle.config.json")));
    if (overlay && overlay.vcs && Array.isArray(overlay.vcs.protectedBranches)) {
      return [...overlay.vcs.protectedBranches, ...(overlay.vcs.maintainedBranches || [])];
    }
  }
  return DEFAULT_PROTECTED;
}

// Splits shell text into simple commands (arrays of words). Quotes, comments and here-documents are honoured;
// substitutions and expansions are kept as plain text.
function commandsOf(text) {
  const commands = [[]];
  const hereDocs = [];
  let word = null;
  const endWord = () => { if (word !== null) commands[commands.length - 1].push(word); word = null; };
  const endCommand = () => { endWord(); if (commands[commands.length - 1].length) commands.push([]); };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\\") {
      if (text[i + 1] !== "\n") word = (word || "") + (text[i + 1] || "");
      i++;
    } else if (c === "'" || c === '"') {
      let end = i + 1;
      while (end < text.length && text[end] !== c) end += c === '"' && text[end] === "\\" ? 2 : 1;
      word = (word || "") + text.slice(i + 1, end);
      i = end;
    } else if (c === "#" && word === null) {
      while (i + 1 < text.length && text[i + 1] !== "\n") i++;
    } else if (c === "<" && text[i + 1] === "<" && text[i + 2] !== "<") {
      const m = /^<<(-?)[ \t]*(?:'([^'\n]*)'|"([^"\n]*)"|\\?([^\s;&|<>()]+))/.exec(text.slice(i, i + 200));
      endWord();
      if (m) { hereDocs.push({ tabs: m[1] === "-", end: m[2] ?? m[3] ?? m[4] }); i += m[0].length - 1; } else i++;
    } else if (c === "\n") {
      endCommand();
      while (hereDocs.length) i = skipHereDoc(text, i, hereDocs.shift());
    } else if (";&|()".includes(c)) endCommand();
    else if (c === " " || c === "\t" || c === "\r") endWord();
    else word = (word || "") + c;
  }
  endWord();
  return commands.filter((words) => words.length);
}

// `at` is the newline before the body; returns the index of the newline after the delimiter line.
function skipHereDoc(text, at, doc) {
  let start = at + 1;
  while (start < text.length) {
    let end = text.indexOf("\n", start);
    if (end < 0) end = text.length;
    const line = text.slice(start, end).replace(/\r$/, "");
    if ((doc.tabs ? line.replace(/^\t+/, "") : line) === doc.end) return end;
    start = end + 1;
  }
  return text.length;
}

// { verb, args, dir } for a git command, or null. Leading assignments and shell keywords are skipped.
function gitCall(words, cwd) {
  let i = 0;
  while (i < words.length && (/^[A-Za-z_]\w*=/.test(words[i]) || ["{", "!", "then", "do", "else", "time"].includes(words[i]))) i++;
  if (!/^(?:.*[\\/])?git(?:\.exe)?$/.test(words[i] || "")) return null;
  let dir = cwd;
  for (i++; i < words.length && words[i].startsWith("-"); i++) {
    if (words[i] === "-C") dir = path.resolve(dir, words[++i] || "");
    else if (["-c", "--git-dir", "--work-tree", "--namespace"].includes(words[i])) i++;
  }
  return { verb: words[i], args: words.slice(i + 1), dir };
}

function judgeGit(call, moved) {
  const checkout = checkoutAt(call.dir);
  if (!checkout) return null;
  const cycles = checkoutTops(checkout).flatMap(cyclesIn);
  if (!cycles.length) return null;
  const { verb, args } = call;
  const own = cycles.find((s) => s.branch === checkout.branch);
  const moves = FROZEN.has(verb) || (verb === "worktree" && ["remove", "move"].includes(args[0]));
  if (moves && own && own.gitFreeze && own.gitFreeze.active === true && !(verb === "stash" && STASH_READS.has(args[0]))) {
    return "the cycle's `gitFreeze` is active: a reviewer is reading this tree. Wait for the job to finish, or cancel it "
      + "and release the freeze in the state file (docs/external-review.md), then run the command again.";
  }
  if (verb === "stash" && checkout.linked && !STASH_READS.has(args[0])) {
    return "no `git stash` in a linked worktree: all worktrees share one stash, so another session can take or drop it. "
      + "Save the change with `git diff > <file>` or commit it on this feature branch.";
  }
  if (verb === "commit" && !moved && protectedBranches(checkout).includes(checkout.branch)) {
    const name = BRANCH_RE.test(checkout.branch) ? ` \`${checkout.branch}\`` : "";
    return `no commit on the protected branch${name}. Create a feature branch first (\`git switch -c feature/<name>\` `
      + "keeps the changes), then commit there.";
  }
  return null;
}

function judgeBash(command, cwd) {
  if (!command.includes("git")) return null;
  let dir = cwd;
  const moved = new Set(); // checkouts where an earlier part of the same command changes the branch
  for (const words of commandsOf(command)) {
    if (words[0] === "cd" && words[1]) { dir = path.resolve(dir, words[1]); continue; }
    const call = gitCall(words, dir);
    if (!call) continue;
    const reason = judgeGit(call, moved.has(call.dir));
    if (reason) return reason;
    if (call.verb === "switch" || call.verb === "checkout") moved.add(call.dir);
  }
  return null;
}

function judgeSpawn(input, cwd) {
  if (input.model || input.subagent_type === "fork") return null;
  const checkout = checkoutAt(cwd);
  if (!checkout || !cyclesIn(checkout.top).some((s) => s.branch === checkout.branch && s.stage !== "parked")) return null;
  return "pass `model` explicitly on every agent of a running cycle: copy it from `state.models[<stage>]`. Without it the "
    + "agent type's own default overrides the routing the user confirmed.";
}

function judge(event) {
  const { tool_name: tool, tool_input: input, cwd } = event;
  if (!input || typeof input !== "object" || typeof cwd !== "string") return null;
  if (SPAWN_TOOLS.has(tool)) return judgeSpawn(input, cwd);
  return tool === "Bash" && typeof input.command === "string" ? judgeBash(input.command, cwd) : null;
}

function readStdin(done) {
  const chunks = [];
  let size = 0;
  process.stdin.on("error", () => {});
  process.stdin.on("data", (chunk) => {
    size += chunk.length;
    if (size > MAX_STDIN) process.stdin.destroy();
    else chunks.push(chunk);
  });
  process.stdin.on("end", () => done(json(Buffer.concat(chunks).toString("utf8"))));
}

if (ON_VALUES.has(String(process.env.SHIP_CYCLE_GUARD || "").trim().toLowerCase())) {
  readStdin((event) => {
    let reason = null;
    try { reason = event && judge(event); } catch (_) { reason = null; }
    if (!reason) return;
    process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: "PreToolUse",
      permissionDecision: "deny", permissionDecisionReason: `ship-cycle guard: ${reason}` } }));
  });
}
