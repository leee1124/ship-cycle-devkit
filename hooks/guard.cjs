#!/usr/bin/env node
// ship-cycle guard (#203): PreToolUse hook for the rules that have no exceptions and can be checked mechanically.
// Opt-in: silent unless SHIP_CYCLE_GUARD is on, and only while a non-terminal cycle exists in this checkout or a
// linked worktree. It denies
//   1. `git commit` on a protected or maintained branch (core rule 4);
//   2. an agent spawned without an explicit `model` while this branch's cycle runs (core rule 6; forks exempt);
//   3. a git command that moves the branch or the worktree while the cycle's `gitFreeze` is active (`git worktree`
//      add/remove/move/prune: any cycle's freeze, except a `releaseOn: "snapshot"` freeze's own `add --detach`);
//   4. `git stash` in a linked worktree (all worktrees share one stash).
//
// A guardrail, not a boundary: it reads the command text, so an alias, a script or `bash -c` gets past it. Anything it
// cannot read (a directory, a branch) it lets through (fail-open), and it exits 0 on every path. No network, no child process; a denial prints
// fixed text plus, at most, a branch name that matches BRANCH_RE.
"use strict";

const fs = require("fs");
const path = require("path");

const ON_VALUES = new Set(["on", "1", "true", "yes", "enabled"]);
const TERMINAL = new Set(["complete", "failed", "cancelled"]);
const DEFAULT_PROTECTED = ["main", "master", "dev"];
const FROZEN = new Set(["commit", "merge", "rebase", "reset", "checkout", "switch", "cherry-pick", "revert", "pull", "am",
  "stash", "restore", "clean", "push", "apply", "rm", "mv", "update-ref"]);
const WORKTREE_WRITES = new Set(["add", "remove", "move", "prune"]);
const STASH_SAFE = new Set(["list", "show", "create"]); // none of them touches the stash list or the tree
// The options that create the branch moved to; the name may be attached (`-bfoo`, `--orphan=foo`).
const CREATE_FLAGS = { switch: /^(?:-[A-Za-z]*?[cC]|--(?:force-)?create(?:=|$)|--orphan(?:=|$))([\s\S]*)$/,
  checkout: /^(?:-[A-Za-z]*?[bB]|--orphan(?:=|$))([\s\S]*)$/ };
const DRY_RUN_VERBS = new Set(["clean", "push", "rm", "mv", "prune"]); // where `-n` means --dry-run
const SHORT_FLAGS_RE = /^-[A-Za-z]+$/; // a cluster like `-fd`; which letters it holds is checked apart
const APPLY_READS = new Set(["--check", "--stat", "--numstat", "--summary"]);
const KEYWORDS = new Set(["{", "!", "then", "do", "else", "time", "if", "elif", "while", "until"]);
// Commands that run another command: the options of each that take a separate value.
const WRAPPERS = new Map([["env", ["-u", "--unset"]], ["timeout", ["-k", "--kill-after", "-s", "--signal"]],
  ["command", []], ["exec", ["-a"]], ["nohup", []], ["nice", ["-n", "--adjustment"]]]);
// Going to the top of the current checkout does not leave it.
const TOPLEVEL_CD_RE = /\bcd[ \t]+("?)\$\(git rev-parse --show-toplevel\)\1(?=[ \t]*(?:$|[;&|\n)]))/g;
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
  if (isNetworkPath(common)) return null;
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

// Splits shell text into simple commands (arrays of words), with "(" and ")" between them where a subshell or `$(`
// opens and closes. Quotes, comments, here-documents and redirections (dropped with their target) are honoured;
// expansions are kept as plain text. With `nested`, reading stops at the `)` closing the substitution that starts at `from`. Returns { commands, end }.
function scan(text, from = 0, nested = false) {
  const commands = [];
  const hereDocs = [];
  let words = [];
  let word = null;
  let depth = 0;
  let target = false; // the next word is a redirection's target
  // Inside `(( ))`, `<` and `>` are operators: the depth at which it opened, else null.
  let arithmetic = nested && text[from] === "(" ? 0 : null;
  const endWord = () => {
    if (word !== null) { if (!target) words.push(word); target = false; }
    word = null;
  };
  const endCommand = () => { endWord(); target = false; if (words.length) commands.push(words); words = []; };
  let i = from;
  for (; i < text.length; i++) {
    const c = text[i];
    if (c === "\\") {
      if (text[i + 1] !== "\n") word = (word || "") + (text[i + 1] || "");
      i++;
    } else if (c === "'" || c === '"') {
      const end = closingQuote(text, i);
      word = (word || "") + text.slice(i + 1, end);
      i = end;
    } else if (c === "#" && word === null) {
      while (i + 1 < text.length && text[i + 1] !== "\n") i++;
    } else if (arithmetic === null && (c === "<" || c === ">" || (c === "&" && text[i + 1] === ">"))) {
      if (/^\d+$/.test(word || "")) word = null; // the descriptor in `2>`
      if (c === "<" && text[i + 1] === "<" && text[i + 2] !== "<") {
        const m = /^<<(-?)[ \t]*(?:'([^'\n]*)'|"([^"\n]*)"|\\?([^\s;&|<>()]+))/.exec(text.slice(i, i + 200));
        endWord();
        if (m) { hereDocs.push({ tabs: m[1] === "-", end: m[2] ?? m[3] ?? m[4] }); i += m[0].length - 1; } else i++;
      } else {
        endWord();
        i += /^(<<<|&>>|&>|>>|>\||>&|<&|<>|>|<)/.exec(text.slice(i, i + 3))[0].length - 1;
        target = text[i + 1] !== "("; // `>(cmd)` is a process substitution
      }
    } else if (c === "\n") {
      endCommand();
      while (hereDocs.length) i = skipHereDoc(text, i, hereDocs.shift());
    } else if (c === "(" || c === ")") {
      endCommand();
      if (c === ")" && nested && depth === 0) break;
      if (c === "(" && text[i + 1] === "(" && arithmetic === null) arithmetic = depth;
      depth += c === "(" ? 1 : -1;
      if (arithmetic !== null && c === ")" && depth <= arithmetic) arithmetic = null;
      commands.push(c);
    } else if (";&|".includes(c)) endCommand();
    else if (c === " " || c === "\t" || c === "\r") endWord();
    else word = (word || "") + c;
  }
  endCommand();
  return { commands, end: i };
}

// The index of the quote closing the one at `at`. A `$( … )` inside double quotes is skipped as a unit, so the
// quotes and here-documents of a commit message are never read as commands.
function closingQuote(text, at) {
  const quote = text[at];
  let i = at + 1;
  for (; i < text.length && text[i] !== quote; i++) {
    if (quote !== '"') continue;
    if (text[i] === "\\") i++;
    else if (text[i] === "$" && text[i + 1] === "(") i = scan(text, i + 2, true).end;
  }
  return i;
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

// The words from the command that is really run: assignments, shell keywords and wrappers like `timeout 60` dropped.
function withoutPrefixes(words) {
  let i = 0;
  while (i < words.length) {
    const valued = WRAPPERS.get(words[i]);
    if (/^[A-Za-z_]\w*=/.test(words[i]) || KEYWORDS.has(words[i])) { i++; continue; }
    if (!valued) break;
    const name = words[i];
    for (i++; i < words.length && words[i].startsWith("-"); i++) {
      if (name === "env" && /^(-C|--chdir)/.test(words[i])) return []; // another directory: let through
      if (valued.includes(words[i])) i++;
    }
    if (name === "timeout") i++; // the duration
  }
  return words.slice(i);
}

// `target` seen from `base`, or null (unknown) when it cannot be read from the text or is not a directory.
function directory(base, target) {
  if (!target || target === "-" || /^~|[$`]/.test(target) || isNetworkPath(target)) return null;
  const native = process.platform === "win32" // Git Bash writes `C:\x` as `/c/x`
    ? target.replace(/^\/([A-Za-z])(\/|$)/, (_, drive) => `${drive.toUpperCase()}:\\`) : target;
  if (!path.isAbsolute(native) && (base === null || isNetworkPath(base))) return null;
  const dir = path.isAbsolute(native) ? path.resolve(native) : path.resolve(base, native);
  try { return fs.statSync(dir).isDirectory() ? dir : null; } catch (_) { return null; }
}

// The directory after `cd`, `pushd` or `popd`; undefined for any other command.
function directoryAfter(words, dir) {
  if (words[0] === "popd") return null;
  if (words[0] !== "cd" && words[0] !== "pushd") return undefined;
  return directory(dir, words.slice(1).find((w) => w === "-" || !w.startsWith("-")));
}

// { verb, args, dir } for a git command, or null. `elsewhere`: the command names its own git directory.
function gitCall(words, cwd, elsewhere) {
  if (!/^(?:.*[\\/])?git(?:\.exe)?$/.test(words[0] || "")) return null;
  let dir = elsewhere ? null : cwd;
  let i = 1;
  for (; i < words.length && words[i].startsWith("-"); i++) {
    if (words[i] === "-C") dir = directory(dir, words[++i]);
    else if (/^--git-dir(=|$)/.test(words[i])) { dir = null; if (words[i] === "--git-dir") i++; }
    else if (["-c", "--work-tree", "--namespace"].includes(words[i])) i++;
  }
  return { verb: words[i], args: words.slice(i + 1), dir };
}

const hasFlag = (args, letters, ...long) =>
  args.some((a) => long.includes(a) || (SHORT_FLAGS_RE.test(a) && [...letters].some((l) => a.includes(l))));

// Help, dry runs and `apply`'s reports change nothing. On `commit`, `-n` is --no-verify, not a dry run.
function isHarmless({ verb, args }) {
  const end = args.indexOf("--");
  const options = end < 0 ? args : args.slice(0, end);
  const dryRun = DRY_RUN_VERBS.has(verb === "worktree" ? args[0] : verb) && hasFlag(options, "n");
  const report = verb === "apply" && !options.includes("--apply") && options.some((a) => APPLY_READS.has(a));
  return dryRun || report || options.some((a) => a === "--help" || a === "-h" || a === "--dry-run");
}

function isBranch(checkout, name) {
  if (name.includes("..") || path.isAbsolute(name)) return false;
  try {
    if (fs.statSync(path.join(checkout.commonDir, "refs", "heads", name)).isFile()) return true;
  } catch (_) { /* not a loose ref */ }
  const packed = smallFile(path.join(checkout.commonDir, "packed-refs"), 8 * 1024 * 1024) || "";
  return packed.split(/\r?\n/).some((line) => line.endsWith(` refs/heads/${name}`));
}

// The branch a call leaves the checkout on: a name, null (unknown) or undefined (unchanged).
function branchAfter({ verb, args, dir }, checkout, branch) {
  const names = args.filter((a) => !a.startsWith("-") && a !== "");
  if (verb === "branch") {
    if (!hasFlag(args, "mM", "--move")) return undefined;
    if (names.length === 1) return names[0];
    return names[0] === branch ? names[1] : undefined;
  }
  if (!Object.prototype.hasOwnProperty.call(CREATE_FLAGS, verb)) return undefined;
  for (let i = 0; i < args.length; i++) {
    const create = CREATE_FLAGS[verb].exec(args[i]);
    if (create) return create[1] || args[i + 1] || null;
  }
  if (args.some((a) => a === "-" || a === "-d" || a === "--detach")) return null;
  if (verb === "switch") return names[0] || null;
  const paths = args.indexOf("--"); // a trailing `--` only says that the name before it is a branch
  if ((paths >= 0 && paths < args.length - 1) || names.length !== 1) return undefined; // paths are restored
  if (isBranch(checkout, names[0])) return names[0];
  return fs.existsSync(path.resolve(dir, names[0])) ? undefined : null;
}

const isFrozen = (state) => Boolean(state && state.gitFreeze && state.gitFreeze.active === true);

// docs/external-review.md: under its own `releaseOn: "snapshot"` freeze a cycle pins the head in a detached worktree.
function isSnapshotCapture(args, frozen, branch) {
  return args[0] === "add" && args.some((a) => a === "--detach" || a === "-d")
    && frozen.every((s) => s.branch === branch && s.gitFreeze.releaseOn === "snapshot");
}

function freezeDenies({ verb, args }, cycles, branch) {
  if (verb === "worktree") {
    const frozen = cycles.filter(isFrozen);
    return WORKTREE_WRITES.has(args[0]) && frozen.length > 0 && !isSnapshotCapture(args, frozen, branch);
  }
  const moves = FROZEN.has(verb) || (verb === "branch" && hasFlag(args, "fmMC", "--force", "--move"));
  if (!moves || (verb === "stash" && STASH_SAFE.has(args[0]))) return false;
  return isFrozen(cycles.find((s) => s.branch === branch));
}

// `branch` is the one an earlier part of the same command leaves the checkout on.
function judgeGit(call, checkout, branch) {
  const cycles = checkoutTops(checkout).flatMap(cyclesIn);
  if (!cycles.length) return null;
  const { verb, args } = call;
  if (freezeDenies(call, cycles, checkout.branch)) {
    return "the cycle's `gitFreeze` is active: a reviewer is reading this tree. Wait for the job to finish, or cancel it "
      + "and release the freeze in the state file (docs/external-review.md), then run the command again.";
  }
  if (verb === "stash" && checkout.linked && !STASH_SAFE.has(args[0])) {
    return "no `git stash` in a linked worktree: all worktrees share one stash, so another session can take or drop it. "
      + "Save the change with `git diff > <file>` or commit it on this feature branch.";
  }
  if (verb === "commit" && protectedBranches(checkout).includes(branch)) {
    const name = BRANCH_RE.test(branch) ? ` \`${branch}\`` : "";
    return `no commit on the protected branch${name}. Create a feature branch first (\`git switch -c feature/<name>\` `
      + "keeps the changes), then commit there.";
  }
  return null;
}

// One git call of a command; `branches` carries what earlier calls did to each checkout's branch.
function judgeCall(call, branches) {
  const checkout = call.dir === null || isHarmless(call) ? null : checkoutAt(call.dir);
  if (!checkout) return null;
  const branch = branches.has(checkout.gitDir) ? branches.get(checkout.gitDir) : checkout.branch;
  const reason = judgeGit(call, checkout, branch);
  const next = branchAfter(call, checkout, branch);
  if (next !== undefined) branches.set(checkout.gitDir, next);
  return reason;
}

function judgeBash(command, cwd) {
  if (!command.includes("git")) return null;
  const text = command.replace(TOPLEVEL_CD_RE, "cd .");
  let dir = cwd;
  const outer = []; // the directory to restore when each subshell closes
  const branches = new Map();
  for (const item of scan(text).commands) {
    if (item === "(") outer.push(dir);
    else if (item === ")") dir = outer.length ? outer.pop() : dir;
    else {
      const words = withoutPrefixes(item);
      const changed = directoryAfter(words, dir);
      if (changed !== undefined) { dir = changed; continue; }
      const prefix = item.slice(0, item.length - words.length);
      const call = gitCall(words, dir, prefix.some((w) => w.startsWith("GIT_DIR=")));
      const reason = call && judgeCall(call, branches);
      if (reason) return reason;
    }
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
