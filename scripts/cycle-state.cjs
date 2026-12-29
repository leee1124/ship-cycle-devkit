#!/usr/bin/env node
// Writes a cycle's state file and its gate-log row in one call, so neither falls behind the other (#196), and applies
// the epic hand-off after a merge (#202). Shapes and rules: docs/state-file.md, docs/gate-log.md. Dependency-free.
//
//   node cycle-state.cjs gate   --state F --gate G6 --result pass --tree <id> [--evidence T]
//   node cycle-state.cjs gate   --state F --gate G8 --result fail --tree <id> [--loop count|keep|none]
//        a fail counts the loop on G1-G9 and is bare on G10-G13; `keep` shows the stored count without adding to it
//   node cycle-state.cjs clear  --state F --gate G8 --evidence T
//   node cycle-state.cjs stage  --state F --to sc-review [--result enter|resume] [--evidence T]
//   node cycle-state.cjs route  --state F --result confirmed|grew|reconfirmed --evidence T
//   node cycle-state.cjs check  --state F
//   node cycle-state.cjs epic-handoff --state F --log <archived log> --pr <url> --notes T
//
// Exit: 0 done (check: they match) | 1 check found a mismatch | 2 refused, nothing written
//       | 3 the state was written but the log row was not: append the printed row by hand.
"use strict";

const fs = require("fs");
const path = require("path");

const GATES = ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G7b", "G8", "G9", "G10", "G11", "G12", "G13"];
const TREE_GATES = new Set(["G5", "G6", "G7", "G7b", "G8", "G9"]);
const STAGES = ["sc-brainstorm", "sc-design", "sc-tdd", "sc-implement", "sc-review", "sc-qa", "sc-ship",
  "complete", "failed", "cancelled"]; // `parked` has its own steps (docs/state-resume.md - Parking)
const RESULTS = ["pass", "fail", "degrade", "checklist", "skip"];
const LOOP_CAP = 3;
const CELL_MAX = 200;
const LOCK_WAIT_MS = Number(process.env.SHIP_CYCLE_LOCK_WAIT_MS) || 10000;
const OPTIONS = {
  gate: ["gate", "result", "tree", "evidence", "loop"], clear: ["gate", "evidence"],
  stage: ["to", "result", "evidence"], route: ["result", "evidence"], check: [],
  "epic-handoff": ["log", "pr", "notes"],
};

class Refused extends Error {}
const refuse = (message) => { throw new Refused(message); };
const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);

function parse(argv) {
  const [command, ...rest] = argv;
  if (!has(OPTIONS, command || "")) refuse(`unknown command ${command}: use ${Object.keys(OPTIONS).join(", ")}`);
  const options = {};
  for (let i = 0; i < rest.length; i++) {
    const name = rest[i].replace(/^--/, "");
    if (!rest[i].startsWith("--") || !["state", ...OPTIONS[command]].includes(name)) refuse(`unknown option ${rest[i]}`);
    if (i + 1 >= rest.length) refuse(`${rest[i]} needs a value`);
    else options[name] = rest[++i];
  }
  if (!options.state) refuse("--state is required");
  return { command, options };
}

function readJson(file) {
  let text;
  try { text = fs.readFileSync(file, "utf8"); } catch (e) { return refuse(`cannot read ${file}: ${e.message}`); }
  let data;
  try { data = JSON.parse(text); } catch (e) { return refuse(`${file} is not valid JSON: ${e.message}`); }
  if (!data || typeof data !== "object" || Array.isArray(data)) refuse(`${file} is not a JSON object`);
  return data;
}

function writeJson(file, data) {
  const temp = `${file}.${process.pid}.tmp`; // same folder, so the rename replaces the file in one step
  fs.writeFileSync(temp, `${JSON.stringify(data, null, 2)}\n`);
  fs.renameSync(temp, file);
}

// Runs `work` while holding `<file>.lock`, so two calls cannot overwrite each other. A lock left by a crash is
// reported, never stolen.
function locked(file, work) {
  const lock = `${file}.lock`;
  const pause = new Int32Array(new SharedArrayBuffer(4));
  for (const end = Date.now() + LOCK_WAIT_MS; ;) {
    try {
      fs.writeFileSync(lock, String(process.pid), { flag: "wx" });
      break;
    } catch (e) {
      const busy = e.code === "EEXIST" || e.code === "EPERM"; // EPERM: Windows, while another call deletes it
      if (!busy) refuse(`cannot create ${lock}: ${e.message}`);
      if (Date.now() >= end) refuse(`${lock} is held by another call; if no such process runs, delete that lock file`);
      Atomics.wait(pause, 0, 0, 20);
    }
  }
  try { return work(); } finally { fs.rmSync(lock, { force: true }); }
}

// An older file may hold the design gate under the one key "G2/G3".
function splitDesignKey(state) {
  for (const key of ["gates", "gateTrees", "loops"]) {
    const map = state[key];
    if (!map || !has(map, "G2/G3")) continue;
    for (const id of key === "loops" ? ["G3"] : ["G2", "G3"]) if (!has(map, id)) map[id] = map["G2/G3"];
    delete map["G2/G3"];
  }
}

function openLog(stateFile, state) {
  const file = stateFile.replace(/\.json$/, ".log.md");
  if (file === stateFile || !fs.existsSync(file)) refuse(`no gate log at ${file}: create it as in docs/gate-log.md`);
  const text = fs.readFileSync(file, "utf8");
  const header = /^<!-- ship-cycle gate log · branch: (.+?) · goal:/.exec(text);
  if (header && state.branch && header[1] !== state.branch) refuse(`the gate log belongs to branch ${header[1]}`);
  return { file, text };
}

// Order matters: newlines, then the cut, then the escape (docs/gate-log.md - Cell escaping).
function cell(raw) {
  let text = String(raw || "").replace(/\r\n|\r|\n/g, " ").trim();
  if (Array.from(text).length > CELL_MAX) text = `${Array.from(text).slice(0, CELL_MAX - 1).join("")}…`;
  return text.replace(/\|/g, "\\|") || "—";
}

function save(stateFile, state, log, gate, result, evidence) {
  const at = new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  const row = `| ${at} | ${cell(state.stage)} | ${gate} | ${cell(result)} | ${cell(evidence)} |`;
  writeJson(stateFile, state);
  try {
    fs.appendFileSync(log.file, `${log.text.endsWith("\n") ? "" : "\n"}${row}\n`);
  } catch (e) {
    process.stderr.write(`cycle-state: state written, log row NOT written (${e.message}). Append:\n${row}\n`);
    return 3;
  }
  process.stdout.write(`${row}\n`);
  return 0;
}

function gateIds(gate) {
  const ids = gate === "G2/G3" ? ["G2", "G3"] : [gate];
  return ids.every((id) => GATES.includes(id)) ? ids : refuse(`unknown gate ${gate}`);
}

function setGate(state, options) {
  const { result, tree } = options;
  const ids = gateIds(options.gate);
  if (/^n\/a\b/.test(result || "") ? !/^n\/a: \S/.test(result) : !RESULTS.includes(result)) {
    refuse(`result ${result} is not one of ${RESULTS.join(", ")} or "n/a: <reason>"`);
  }
  const onTree = ids.some((id) => TREE_GATES.has(id));
  if (onTree && !tree && result !== "skip") {
    if (!result.startsWith("n/a")) refuse(`${options.gate} ${result} needs --tree, the tree it was judged on`);
    process.stderr.write("cycle-state: no --tree: fine for a config n/a; one that depends on the diff is cleared on resume\n");
  }
  const loop = options.loop || (GATES.indexOf(ids[0]) < GATES.indexOf("G10") ? "count" : "none");
  if (!["count", "keep", "none"].includes(loop)) refuse(`--loop ${loop} is not count, keep or none`);
  for (const key of ["gates", "gateTrees", "loops"]) state[key] = state[key] || {};
  for (const id of ids) {
    state.gates[id] = result;
    if (onTree && tree) state.gateTrees[id] = tree;
    else delete state.gateTrees[id];
  }
  let shown = result;
  if (result === "fail" && loop !== "none") {
    const id = ids[ids.length - 1];
    state.loops[id] = (state.loops[id] || 0) + (loop === "count" ? 1 : 0);
    shown = `fail (loop ${state.loops[id]}/${LOOP_CAP})`;
  }
  return [options.gate, shown, [options.evidence, onTree && tree && `tree ${tree}`].filter(Boolean).join(" · ")];
}

function clearGate(state, options) {
  if (!options.evidence) refuse("clear needs --evidence: why the recorded result no longer holds");
  for (const id of gateIds(options.gate)) {
    if (state.gates) delete state.gates[id];
    if (state.gateTrees) delete state.gateTrees[id];
  }
  return [options.gate, "cleared", options.evidence];
}

function setStage(state, options) {
  if (!STAGES.includes(options.to)) refuse(`stage ${options.to} is not one of ${STAGES.join(", ")}`);
  const result = options.result || (options.to.startsWith("sc-") ? "enter" : options.to);
  if (!["enter", "resume", options.to].includes(result)) refuse(`result ${result} does not fit a stage row`);
  state.stage = options.to;
  return ["—", result, options.evidence];
}

function routeRow(_state, options) {
  if (!["confirmed", "grew", "reconfirmed"].includes(options.result)) refuse(`route result ${options.result} is unknown`);
  if (!options.evidence) refuse("route needs --evidence: the state.route keys that changed");
  return ["route", options.result, options.evidence];
}

function loggedGates(text) {
  const last = {};
  for (const line of text.split(/\r?\n/)) {
    const cells = line.split(/(?<!\\)\|/).map((c) => c.trim());
    if (cells.length < 7) continue;
    const [, , , gate, result, evidence] = cells;
    const ids = gate === "G2/G3" ? ["G2", "G3"] : [gate];
    if (!ids.every((id) => GATES.includes(id))) continue;
    if (evidence.startsWith("releaseChecklist.") || result.startsWith("deferred:")) continue;
    for (const id of ids) last[id] = result === "cleared" ? "-" : result.replace(/^fail \(loop.*$/, "fail");
  }
  return last;
}

function check(state, log) {
  const logged = loggedGates(log.text);
  const recorded = state.gates || {};
  const wrong = [];
  for (const id of GATES) {
    const inState = has(recorded, id) ? cell(recorded[id]) : "-";
    if (inState !== (logged[id] || "-")) wrong.push(`${id}: state ${inState}, log ${logged[id] || "-"}`);
  }
  process.stdout.write(`${wrong.length ? wrong.join("\n") : "state and gate log match"}\n`);
  return wrong.length ? 1 : 0;
}

function epicHandoff(state, options) {
  if (!state.epic || !state.epic.file) refuse("this cycle has no state.epic.file");
  if (!fs.existsSync(state.epic.file)) refuse(`the epic file ${state.epic.file} is missing`);
  return locked(state.epic.file, () => applyHandoff(state, options));
}

function applyHandoff(state, options) {
  for (const name of ["log", "pr", "notes"]) if (!has(options, name)) refuse(`epic-handoff needs --${name}`);
  if (options.notes.split("\n").length > 10) refuse("--notes is limited to 10 lines");
  const epic = readJson(state.epic.file);
  const item = (epic.plan || []).find((p) => p.id === state.epic.pr);
  if (!item) refuse(`plan item ${state.epic.pr} is not in the epic file`);
  if (item.status === "merged") refuse(`${item.id} is already merged: the hand-off was applied before`);
  const open = (epic.carries || []).filter((k) => k.target === item.id && k.status === "open").map((k) => k.id);
  if (open.length) refuse(`open carries target ${item.id}: ${open.join(", ")}`);
  if (item.reverts) {
    const undone = epic.plan.find((p) => p.id === item.reverts) || refuse(`${item.id} reverts an unknown item`);
    undone.revertedBy = item.id;
  }
  Object.assign(item, { status: "merged", pr: options.pr });
  const next = epic.plan.find((p) => p.status === "planned" || p.status === "active");
  epic.current = next ? next.id : null;
  epic.handoffs = [...(epic.handoffs || []), { from: item.id, at: new Date().toISOString(), log: options.log,
    artifactDir: state.artifactDir || null, notes: options.notes }];
  writeJson(state.epic.file, epic);
  process.stdout.write(`${item.id} merged, current ${epic.current}\n`);
  return 0;
}

function main(argv) {
  const { command, options } = parse(argv);
  const file = path.resolve(options.state);
  if (command === "epic-handoff") return epicHandoff(readJson(file), options);
  if (command === "check") return run(command, options, file);
  readJson(file); // a missing file is reported as such, not as a failed lock
  return locked(file, () => run(command, options, file));
}

function run(command, options, file) {
  const state = readJson(file);
  const log = openLog(file, state);
  splitDesignKey(state);
  if (command === "check") return check(state, log);
  const change = { gate: setGate, clear: clearGate, stage: setStage, route: routeRow }[command];
  return save(file, state, log, ...change(state, options));
}

try {
  process.exitCode = main(process.argv.slice(2));
} catch (e) {
  process.stderr.write(`cycle-state: ${e instanceof Refused ? "refused, nothing written: " : ""}${e.message}\n`);
  process.exitCode = 2;
}
