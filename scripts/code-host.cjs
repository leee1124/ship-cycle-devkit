#!/usr/bin/env node
// The `rest` code-host adapter (#202): the five capabilities of PREFLIGHT Stage 0.7 over the GitHub REST API, for a
// machine without a host CLI. It runs only when the cycle's state records `env.host.adapter: "rest"`, which the user
// consents to at G1. The token comes from `git credential fill`, stays in memory and is never printed. GitHub.com only.
//
//   node code-host.cjs pr-create    --state F --repo o/r --title T --head B --base B --body-file P
//   node code-host.cjs pr-read      --state F --repo o/r --number N      (waits until the host knows `mergeable`)
//   node code-host.cjs pr-merge     --state F --repo o/r --number N --head-sha <40 hex> --method squash|merge|rebase
//                                   [--title T]      (a moved head is refused by the host; the merge is read back)
//   node code-host.cjs issue-create --state F --repo o/r --title T --body-file P
//   node code-host.cjs issue-list   --state F --repo o/r
//
// Prints JSON. Exit: 0 done | 1 the host refused, or the merge is not confirmed | 2 refused here, nothing was sent.
"use strict";

const fs = require("fs");
const { spawnSync } = require("child_process");

const COMMANDS = {
  "pr-create": ["title", "head", "base", "body-file"], "pr-read": ["number"],
  "pr-merge": ["number", "head-sha", "method"], "issue-create": ["title", "body-file"], "issue-list": [],
};
const OPTIONAL = { "pr-merge": ["title"] };
const POLLS = 20;
const POLL_MS = Number(process.env.SHIP_CYCLE_POLL_MS) || 3000;

class Refused extends Error {}
const refuse = (message) => { throw new Refused(message); };

function parse(argv) {
  const [command, ...rest] = argv;
  if (!Object.prototype.hasOwnProperty.call(COMMANDS, command || "")) {
    refuse(`unknown command: use ${Object.keys(COMMANDS).join(", ")}`);
  }
  const needed = ["state", "repo", ...COMMANDS[command]];
  const options = {};
  for (let i = 0; i < rest.length; i += 2) {
    const name = rest[i].replace(/^--/, "");
    if (!rest[i].startsWith("--") || ![...needed, ...(OPTIONAL[command] || [])].includes(name)) {
      refuse(`unknown option ${rest[i]}`);
    }
    if (rest[i + 1] === undefined) refuse(`${rest[i]} needs a value`);
    options[name] = rest[i + 1];
  }
  for (const name of needed) if (!options[name]) refuse(`--${name} is required`);
  if (!/^[A-Za-z0-9][\w-]*\/[A-Za-z0-9_][\w.-]*$/.test(options.repo)) refuse("--repo must be <owner>/<name>");
  if (options.number && !/^[1-9]\d*$/.test(options.number)) refuse("--number must be a number");
  if (options["head-sha"] && !/^[0-9a-f]{40}$/.test(options["head-sha"])) refuse("--head-sha must be the full 40-digit id");
  if (options.method && !["squash", "merge", "rebase"].includes(options.method)) refuse(`unknown method ${options.method}`);
  return { command, options };
}

function requireConsent(stateFile) {
  let state;
  try { state = JSON.parse(fs.readFileSync(stateFile, "utf8")); } catch (e) { refuse(`cannot read the state: ${e.message}`); }
  const adapter = state && state.env && state.env.host && state.env.host.adapter;
  if (adapter !== "rest") refuse(`state.env.host.adapter is ${adapter}, not rest: the user has not agreed to this at G1`);
}

function apiBase() {
  const override = process.env.SHIP_CYCLE_TEST_API; // tests only: the token must never go to another host
  if (!override) return "https://api.github.com";
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(override)) refuse("SHIP_CYCLE_TEST_API accepts a loopback address only");
  return override;
}

function readToken() {
  const git = spawnSync("git", ["credential", "fill"], { input: "protocol=https\nhost=github.com\n\n",
    encoding: "utf8", env: { ...process.env, GIT_TERMINAL_PROMPT: "0" }, timeout: 15000 });
  const match = git.status === 0 ? /^password=(.+)$/m.exec(git.stdout) : null;
  return match ? match[1] : refuse("git has no stored credential for github.com");
}

function client(base, token, repo) {
  return async (method, route, body) => {
    const response = await fetch(`${base}/repos/${repo}${route}`, {
      method, redirect: "error", signal: AbortSignal.timeout(30000), body: body && JSON.stringify(body),
      headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "User-Agent": "ship-cycle-devkit" },
    });
    const data = await response.json().catch(() => ({}));
    if (response.ok) return data;
    const details = (data.errors || []).map((e) => e.message).filter(Boolean).join("; ");
    throw new Error(`${method} ${route}: ${response.status} ${data.message || ""}${details ? ` (${details})` : ""}`);
  };
}

const shownPr = (p) => ({ number: p.number, url: p.html_url, state: p.state, merged: Boolean(p.merged),
  mergeable: p.mergeable, mergeableState: p.mergeable_state, mergeSha: p.merged ? p.merge_commit_sha : null,
  head: p.head.sha, base: p.base.ref });
const shownIssue = (i) => ({ number: i.number, title: i.title, state: i.state, url: i.html_url });

async function readPr(api, number, ready) {
  for (let left = POLLS; ; left--) {
    const pull = await api("GET", `/pulls/${number}`);
    if (left <= 1 || ready(pull)) return pull;
    await new Promise((resolve) => { setTimeout(resolve, POLL_MS); });
  }
}

async function mergePr(api, options) {
  const body = { sha: options["head-sha"], merge_method: options.method };
  if (options.title) body.commit_title = options.title;
  await api("PUT", `/pulls/${options.number}/merge`, body);
  const pull = await readPr(api, options.number, (p) => p.merged);
  if (!pull.merged || !pull.merge_commit_sha) throw new Error(`merge of #${options.number} is not confirmed: no teardown`);
  return shownPr(pull);
}

async function listIssues(api) {
  const all = [];
  for (let page = 1; ; page++) {
    const batch = await api("GET", `/issues?state=open&per_page=100&page=${page}`);
    all.push(...batch.filter((i) => !i.pull_request).map(shownIssue)); // the API lists PRs as issues too
    if (batch.length < 100) return all;
  }
}

async function main(argv) {
  const { command, options } = parse(argv);
  requireConsent(options.state);
  const body = options["body-file"] && fs.readFileSync(options["body-file"], "utf8");
  const base = apiBase();
  const api = client(base, readToken(), options.repo);
  const { title, head, number } = options;
  switch (command) {
    case "pr-create": return shownPr(await api("POST", "/pulls", { title, head, base: options.base, body }));
    case "pr-read": return shownPr(await readPr(api, number, (p) => p.merged || p.state !== "open" || p.mergeable !== null));
    case "pr-merge": return mergePr(api, options);
    case "issue-create": return shownIssue(await api("POST", "/issues", { title, body }));
    default: return listIssues(api);
  }
}

main(process.argv.slice(2)).then(
  (result) => { process.stdout.write(`${JSON.stringify(result, null, 2)}\n`); },
  (e) => {
    const cause = e.cause && e.cause.code ? ` (${e.cause.code})` : "";
    process.stderr.write(`code-host: ${e instanceof Refused ? "refused, nothing sent: " : ""}${e.message}${cause}\n`);
    process.exitCode = e instanceof Refused || e.code === "ENOENT" ? 2 : 1;
  },
);
