#!/usr/bin/env python3
"""Compare review setups on the seeded-defect tasks in evals/review-tasks/ (#205).

`prepare` builds the repo a reviewer sees, `run` asks one `claude -p` agent per role to review it, `judge`
writes a role-blind sheet of the findings, and `report` scores three arms composed from the same runs.
Prompts come from skills/sc-review/SKILL.md at run time. Stdlib only. Live runs cost money and are never
part of CI; review_compare_test.py drives this file with a fake `claude`. See evals/README.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

KIT = Path(__file__).resolve().parent.parent
TASKS_DIR = KIT / "evals" / "review-tasks"
SKILL = KIT / "skills" / "sc-review" / "SKILL.md"
DEFAULT_RUNS = Path.home() / ".cache" / "ship-cycle" / "review-compare"

SPEC_LENSES = ("security", "quality", "performance", "algorithm")
ROLES = SPEC_LENSES + ("combined", "cold")
ARMS = {"A": ("combined",), "B": ("combined", "cold"), "C": SPEC_LENSES + ("cold",)}
SEVERITIES = ("Critical", "High", "Medium", "Low")
TOKEN_KEYS = ("in", "out", "cache")
MIN_RUN_USD = 0.25
OK, UNDETERMINED = "ok", "undetermined"

# The reviewer gets no shell and no write tool: any allowed `git` or `python3` prefix can read or write any file.
# `--restricted` confines these three to the working directory (claude --help); no live call has verified that.
TOOLS = "Read,Grep,Glob"
EXIT_NOT_STARTED = 3
KEPT_CLAUDE_ENV = ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK",
                   "CLAUDE_CODE_USE_VERTEX")

PREAMBLE = """You are reviewing the latest commit of the repository in the current directory; its diff is below.
Your role: {role} reviewer. Read the code with the Read, Grep and Glob tools before you judge it. You cannot run
commands or change files.
The rules below are part of a larger process. Where they mention state files, pipeline stages or documents
that are not in this repository, skip that part."""

ANSWER = """## Answer format
End your answer with exactly one fenced `json` block that lists every issue you raise (an empty list when
there is none):
```json
{"findings": [{"file": "path", "line": 1, "severity": "Critical|High|Medium|Low", "title": "short", "why": "why it matters"}]}
```"""


class Problem(Exception):
    """A message for the operator; no traceback."""


# ---------- tasks and prompts ----------

def load_task(name: str, tasks_dir: Path = TASKS_DIR) -> dict:
    path = tasks_dir / name / "task.json"
    if not path.is_file():
        raise Problem(f"no such task: {name}")
    return json.loads(path.read_text(encoding="utf-8"))


def task_names(tasks_dir: Path = TASKS_DIR) -> list:
    return sorted(p.parent.name for p in tasks_dir.glob("*/task.json"))


def section(text: str, heading: str) -> str:
    """The `## heading...` section, up to the next `## `."""
    found = re.search(rf"^## {re.escape(heading)}.*?(?=^## |\Z)", text, re.M | re.S)
    if not found:
        raise Problem(f"sc-review has no section '## {heading}'")
    return found.group(0).strip()


def lens_bullet(text: str, lens: str) -> str:
    """One `- **lens**` bullet of the Lenses section, with its indented lines."""
    found = re.search(rf"^- \*\*{lens}\b[^\n]*\n(?:[ \t]+[^\n]*\n)*", section(text, "Lenses") + "\n", re.M)
    if not found:
        raise Problem(f"sc-review has no lens bullet '{lens}'")
    return found.group(0).rstrip()


def spec_block(task: dict) -> str:
    criteria = "\n".join(f"- {c}" for c in task["criteria"])
    return f"## Goal\n{task['goal']}\n\n## Acceptance criteria\n{criteria}"


def build_prompt(role: str, task: dict, skill: str, diff: str) -> str:
    lenses = SPEC_LENSES if role == "combined" else (role,)
    parts = [PREAMBLE.format(role=role), f"## The commit under review\n```diff\n{diff}\n```"]
    if role != "cold":
        parts.append(spec_block(task))
    parts.append(section(skill, "Every review checks"))
    parts.append("## Your lenses\n" + "\n".join(lens_bullet(skill, lens) for lens in lenses))
    parts.append(section(skill, "Output & severity discipline"))
    parts.append(ANSWER)
    return "\n\n".join(parts)


# ---------- prepare ----------

def without_git_env() -> dict:
    """The environment without GIT_*: an inherited GIT_DIR would turn every git call on the operator's repo."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def git(repo: Path, *args: str) -> str:
    env = dict(without_git_env(), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env, text=True,
                          encoding="utf-8").stdout


def inside_checkout(path: Path) -> bool:
    """A `.git` file (worktree) or a `.git` directory with a HEAD; an empty stray one is no checkout."""
    return any((p / ".git").is_file() or (p / ".git" / "HEAD").is_file() for p in (path, *path.parents))


def commit_tree(repo: Path, source: Path, message: str) -> None:
    shutil.copytree(source, repo, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def prepare(task: str, dest: Path | None = None, tasks_dir: Path = TASKS_DIR) -> Path:
    """A fresh repo: the base app, then the change. task.json lies outside both trees."""
    load_task(task, tasks_dir)
    repo = Path(dest) if dest else Path(tempfile.mkdtemp(prefix="work-")) / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    if any(repo.iterdir()) or inside_checkout(repo.resolve()):
        raise Problem(f"{repo} must be empty and outside every git checkout")
    git(repo, "init", "-q", "-b", "main")
    # The reviewer's session reports the repo's git user; without these it would be the operator's.
    git(repo, "config", "user.name", "dev")
    git(repo, "config", "user.email", "dev@example.com")
    commit_tree(repo, tasks_dir / "base", "Initial import")
    commit_tree(repo, tasks_dir / task / "change", "Update app")
    return repo


def task_diff(task: str, tasks_dir: Path = TASKS_DIR) -> str:
    """The reviewed commit's diff, which goes into every role's prompt."""
    repo = prepare(task, tasks_dir=tasks_dir)
    try:
        return git(repo, "diff", "--no-color", "--no-ext-diff", "HEAD~1", "HEAD")
    finally:
        shutil.rmtree(repo.parent, ignore_errors=True)


def digest(*parts: str) -> str:
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


def task_hash(task: str, tasks_dir: Path = TASKS_DIR) -> str:
    """Over what a reviewer can see of the task: both trees, the goal and the criteria, not the seeds."""
    meta = load_task(task, tasks_dir)
    parts = [meta["goal"], *meta["criteria"]]
    for tree in (tasks_dir / "base", tasks_dir / task / "change"):
        for path in sorted(tree.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                parts += [path.relative_to(tree).as_posix(), path.read_bytes().hex()]
    return digest(*parts)


# ---------- run ----------

def command_of(claude: str) -> list:
    return [sys.executable, claude] if claude.endswith(".py") else [claude]


def claude_args(claude: str, model: str, cap: float) -> list:
    """The prompt goes to stdin: with a diff in it, it can pass a command line's length limit."""
    return command_of(claude) + [
        "-p", "--model", model, "--restricted", "--setting-sources", "project", "--strict-mcp-config",
        "--disable-slash-commands", "--output-format", "json", "--max-budget-usd", f"{cap:.2f}",
        "--permission-prompts", "none", "--tools", TOOLS]


def child_env() -> dict:
    """The operator's environment without GIT_* and without what a surrounding Claude session added."""
    return {k: v for k, v in without_git_env().items() if not k.startswith("CLAUDE") or k in KEPT_CLAUDE_ENV}


def parse_findings(answer: str) -> list | None:
    """The findings of the last json block, or None when there is no readable one. Reads one JSON value from the
    block's start, so backticks inside a string do not end it."""
    starts = list(re.finditer(r"^[ \t]*```json[ \t]*\r?\n", answer, re.M))
    if not starts:
        return None
    try:
        data, _ = json.JSONDecoder().raw_decode(answer[starts[-1].end():].lstrip())
        findings = data["findings"]
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(findings, list) or not all(isinstance(f, dict) and f.get("title") for f in findings):
        return None
    return findings


def token_counts(out: dict) -> dict:
    """Totals over every model the session used; `cache` is cache writes plus reads."""
    per_model = list((out.get("modelUsage") or {}).values())
    if per_model:
        keys = (("inputTokens",), ("outputTokens",), ("cacheCreationInputTokens", "cacheReadInputTokens"))
    else:
        per_model = [out.get("usage") or {}]
        keys = (("input_tokens",), ("output_tokens",), ("cache_creation_input_tokens", "cache_read_input_tokens"))
    return {name: sum((u or {}).get(k) or 0 for u in per_model for k in group) for name, group in zip(TOKEN_KEYS, keys)}


def read_outcome(stdout: str, returncode: int) -> dict:
    """What one `claude -p` call left behind. Anything doubtful is undetermined, never zero findings."""
    try:
        out = json.loads(stdout)
        assert isinstance(out, dict)
    except (ValueError, AssertionError):
        return {"state": UNDETERMINED, "reason": f"no JSON result (exit {returncode})"}
    record = {"cost_usd": out.get("total_cost_usd"), "duration_s": (out.get("duration_ms") or 0) / 1000,
              "tokens": token_counts(out), "session_id": out.get("session_id"),
              "models_used": sorted(out.get("modelUsage") or {}), "answer": out.get("result") or "",
              "denials": len(out.get("permission_denials") or [])}
    findings = parse_findings(record["answer"])
    if returncode != 0 or out.get("is_error") or out.get("subtype") != "success":
        return dict(record, state=UNDETERMINED, reason=f"{out.get('subtype')} (exit {returncode})")
    if findings is None:
        return dict(record, state=UNDETERMINED, reason="no readable findings block")
    if not findings and record["denials"]:
        return dict(record, state=UNDETERMINED, reason=f"no findings, but {record['denials']} tool calls were denied")
    return dict(record, state=OK, findings=findings)


def execute(claude: str, prompt: str, model: str, cap: float, task: str, tasks_dir: Path, timeout: int) -> dict:
    repo = prepare(task, tasks_dir=tasks_dir)
    try:
        done = subprocess.run(claude_args(claude, model, cap), cwd=repo, env=child_env(), input=prompt, text=True,
                              encoding="utf-8", capture_output=True, timeout=timeout)
        return dict(read_outcome(done.stdout, done.returncode), stderr=done.stderr[-2000:])
    except subprocess.TimeoutExpired:
        return {"state": UNDETERMINED, "reason": f"timeout after {timeout}s"}
    except OSError as exc:
        return {"state": UNDETERMINED, "reason": f"could not start: {exc}", "cost_usd": 0}
    finally:
        shutil.rmtree(repo.parent, ignore_errors=True)


class Reservation(NamedTuple):
    id: str
    cap: float


class Budget:
    """Total spend across resumes, kept in spend.jsonl. A call's cap is written there before it starts and
    replaced by its cost afterwards, so a killed process leaves the cap counted."""

    def __init__(self, ledger: Path, limit: float, per_run: float):
        self.ledger, self.limit, self.per_run = ledger, limit, per_run
        self.running = 0
        self.stopped = False
        self.changed = threading.Condition()

    def spent(self) -> float:
        if not self.ledger.is_file():
            return 0.0
        costs = {}
        for number, line in enumerate(self.ledger.read_text(encoding="utf-8").splitlines(), 1):
            try:
                entry = json.loads(line)
                costs[entry["id"]] = float(entry["usd"])
            except (ValueError, KeyError, TypeError):
                raise Problem(f"{self.ledger} line {number} is not a whole ledger entry; repair or delete that line "
                              "(a deleted reservation is no longer counted)")
        return sum(costs.values())

    def _write(self, key: str, name: str, usd: float, state: str) -> None:
        with self.ledger.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"id": key, "run": name, "usd": usd, "state": state}) + "\n")

    def reserve(self, name: str) -> Reservation | None:
        """Waits while running calls may still free enough for a full cap; None when the budget is reached or the
        run was stopped."""
        with self.changed:
            while not self.stopped and self.running and self.limit - self.spent() < self.per_run:
                self.changed.wait()
            if self.stopped:
                return None
            cap = min(self.per_run, self.limit - self.spent())
            if cap < MIN_RUN_USD:
                return None
            key = secrets.token_hex(8)
            self._write(key, name, cap, "reserved")
            self.running += 1
            return Reservation(key, cap)

    def settle(self, held: Reservation, name: str, cost: float | None) -> None:
        """An unknown cost counts as the whole cap."""
        with self.changed:
            try:
                self._write(held.id, name, held.cap if cost is None else cost, "settled")
            except BaseException:
                self.stopped = True
                raise
            finally:
                self.running -= 1
                self.changed.notify_all()

    def stop(self) -> None:
        """No further call starts."""
        with self.changed:
            self.stopped = True
            self.changed.notify_all()


@contextmanager
def locked(runs: Path):
    """One `run` per runs directory. A lock left by a killed process is reported, never taken over."""
    path = runs / "lock"
    try:
        with path.open("x", encoding="utf-8") as out:
            out.write(str(os.getpid()))
    except FileExistsError:
        raise Problem(f"{path} exists (process {path.read_text(encoding='utf-8')}): another run uses this "
                      "directory; if that process is gone, delete the file")
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def run_name(task: str, role: str, repeat: int) -> str:
    return f"{task}__{role}__r{repeat}"


def write_json(path: Path, data) -> None:
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data, indent=1), encoding="utf-8")
    part.replace(path)


def pending(runs: Path, tasks: list, roles: list, repeat: int, retry: bool) -> list:
    """The (task, role, repeat) calls with no stored result; with `retry`, the undetermined ones too."""
    todo = []
    for unit in ((t, role, n) for n in range(1, repeat + 1) for t in tasks for role in roles):
        path = runs / f"{run_name(*unit)}.json"
        if not path.is_file() or (retry and json.loads(path.read_text(encoding="utf-8"))["state"] != OK):
            todo.append(unit)
    return todo


def run_one(unit: tuple, args, budget: Budget, inputs: dict) -> tuple:
    """(line to print, whether the call was started). A failure stops the calls not yet started."""
    try:
        return call_one(unit, args, budget, inputs)
    except BaseException:
        budget.stop()
        raise


def call_one(unit: tuple, args, budget: Budget, inputs: dict) -> tuple:
    task, role, repeat = unit
    name = run_name(*unit)
    held = budget.reserve(name)
    if held is None:
        return f"{name}: not started, {'stopped' if budget.stopped else '--max-usd reached'}", False
    prompt, prompt_hash, hashed_task, kit = inputs[task, role]
    record = {"task": task, "role": role, "repeat": repeat, "model": args.model, "cap_usd": held.cap,
              "prompt_hash": prompt_hash, "task_hash": hashed_task, "kit_hash": kit}
    try:
        record.update(execute(args.claude, prompt, args.model, held.cap, task, args.tasks_dir, args.timeout))
        write_json(args.runs / f"{name}.json", record)  # before the ledger: a failed settle keeps the paid result
    except BaseException:
        budget.stop()  # before settling frees the slot for a waiting call
        raise
    finally:
        budget.settle(held, name, record.get("cost_usd"))
    cost = record.get("cost_usd")
    shown = "cost unknown" if cost is None else f"${cost:.2f}"
    return f"{name}: {record['state']} {record.get('reason', '')} {shown}", True


def kit_hash(skill: str) -> str:
    """Over the prompt template and the skill sections, as every role gets them with no task filled in."""
    blank = {"goal": "", "criteria": []}
    return digest(*(build_prompt(role, blank, skill, "") for role in ROLES))


def prompts_for(tasks: list, roles: list, tasks_dir: Path) -> dict:
    """(task, role) -> (prompt, its hash, the task's hash, the kit's hash)."""
    skill = SKILL.read_text(encoding="utf-8")
    kit = kit_hash(skill)
    out = {}
    for task in tasks:
        meta, diff, hashed = load_task(task, tasks_dir), task_diff(task, tasks_dir), task_hash(task, tasks_dir)
        for role in roles:
            prompt = build_prompt(role, meta, skill, diff)
            out[task, role] = (prompt, digest(prompt), hashed, kit)
    return out


def refuse_mixing(records: list, model: str, inputs: dict) -> None:
    """Stored results must come from the model, the skill text and the task version this call would use."""
    kits = {kit for _, _, _, kit in inputs.values()}
    versions = {task: hashed for (task, _), (_, _, hashed, _) in inputs.items()}
    for r in records:
        planned = inputs.get((r["task"], r["role"]))
        if (r.get("model") != model or r.get("kit_hash") not in kits
                or (planned and r.get("prompt_hash") != planned[1])
                or r.get("task_hash") != versions.get(r["task"], r.get("task_hash"))):
            raise Problem(f"{run_name(r['task'], r['role'], r['repeat'])} was stored with another model, prompt or "
                          "task version; use a new --runs directory")


def cmd_run(args) -> int:
    runs = args.runs
    if inside_checkout(runs.resolve()):
        raise Problem("--runs must lie outside every git checkout")
    unknown = sorted(set(args.roles) - set(ROLES))
    if unknown:
        raise Problem(f"unknown roles: {', '.join(unknown)}")
    inputs = prompts_for(args.tasks, args.roles, args.tasks_dir)
    runs.mkdir(parents=True, exist_ok=True)
    budget = Budget(runs / "spend.jsonl", args.max_usd, args.run_usd)
    with locked(runs):
        refuse_mixing(stored_runs(runs), args.model, inputs)
        todo = pending(runs, args.tasks, args.roles, args.repeat, args.retry_undetermined)
        skipped = 0
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            try:
                for line, started in pool.map(lambda unit: run_one(unit, args, budget, inputs), todo):
                    skipped += not started
                    print(line, flush=True)
            except BaseException:  # Ctrl-C included: the pool's exit waits, so stop the waiting threads first
                budget.stop()
                raise
    print(f"spent in this runs directory: ${budget.spent():.2f} (a call of unknown cost counts as its cap)")
    if skipped:
        print(f"{skipped} runs not started; raise --max-usd to run them")
    return EXIT_NOT_STARTED if skipped else 0


# ---------- judge ----------

def stored_runs(runs: Path) -> list:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(runs.glob("*__r*.json"))]


def load_runs(runs: Path) -> list:
    records = stored_runs(runs)
    if not records:
        raise Problem(f"no runs in {runs}")
    return records


def salt_of(runs: Path) -> str:
    """Random per runs directory and kept outside judge/, so a finding id cannot be traced to a role."""
    path = runs / "salt"
    if not path.is_file():
        path.write_text(secrets.token_hex(16), encoding="utf-8")
    return path.read_text(encoding="utf-8")


def finding_id(record: dict, index: int, salt: str) -> str:
    """Stable across sheets for the same finding; a rerun that says something else gets a new id."""
    return "F" + digest(salt, run_name(record["task"], record["role"], record["repeat"]), str(index),
                        json.dumps(record["findings"][index], sort_keys=True))[:10]


def sheet_of(records: list, tasks_dir: Path, salt: str, rng: random.Random) -> dict:
    findings = [dict({k: f.get(k) for k in ("file", "line", "severity", "title", "why")},
                     id=finding_id(r, i, salt), task=r["task"])
                for r in records if r["state"] == OK for i, f in enumerate(r["findings"])]
    rng.shuffle(findings)
    tasks = {name: load_task(name, tasks_dir) for name in sorted({f["task"] for f in findings})}
    how = ("For each finding id give one verdict: a seed id of its task when it names that defect (a list of seed "
           "ids when it names several); `real` when it is true but not seeded; else `false`. Add one label to "
           "repeats of the same issue (`real:<label>`, `false:<label>`). Check the code. Write "
           "{\"<finding id>\": \"<verdict>\"} to verdicts.json next to this file.")
    return {"instructions": how, "tasks": tasks, "findings": findings}


def cmd_judge(args) -> int:
    sheet = sheet_of(load_runs(args.runs), args.tasks_dir, salt_of(args.runs), random.SystemRandom())
    path = args.runs / "judge" / "sheet.json"
    path.parent.mkdir(exist_ok=True)
    write_json(path, sheet)
    print(f"{len(sheet['findings'])} findings -> {path}")
    return 0


def valid_verdict(verdict, seeds: set) -> bool:
    if isinstance(verdict, str):
        return verdict in seeds or verdict in ("real", "false") or verdict.startswith(("real:", "false:"))
    return isinstance(verdict, list) and bool(verdict) and all(isinstance(v, str) and v in seeds for v in verdict)


def check_verdicts(records: list, verdicts: dict, tasks: dict, salt: str) -> None:
    if not isinstance(verdicts, dict):
        raise Problem("the verdicts file must hold one object: {\"<finding id>\": verdict}")
    missing, wrong = [], []
    for r in records:
        seeds = {d["id"] for d in tasks[r["task"]]["defects"]}
        for i in range(len(r.get("findings", []))):
            key = finding_id(r, i, salt)
            if key not in verdicts:
                missing.append(key)
            elif not valid_verdict(verdicts[key], seeds):
                wrong.append(f"{key}={json.dumps(verdicts[key])}")
    if missing or wrong:
        raise Problem(f"verdicts missing: {missing}; not a seed of the task (or a list of them), `real` or "
                      f"`false`: {wrong}")


# ---------- report ----------

def complete_units(records: list) -> dict:
    """(task, repeat) -> {role: record} where every role of every arm has a readable answer. All arms are
    scored on the same units, so an arm with more agents is not scored on an easier set."""
    units: dict = {}
    for r in records:
        if r["state"] == OK:
            units.setdefault((r["task"], r["repeat"]), {})[r["role"]] = r
    needed = {role for roles in ARMS.values() for role in roles}
    return {key: roles for key, roles in sorted(units.items()) if needed <= set(roles)}


def counted(given: list, kind: str) -> tuple:
    """(distinct issues, times raised) among the verdicts of one kind; one label is one issue."""
    raised = [(key, v) for key, v in given if isinstance(v, str) and v.split(":")[0] == kind]
    return len({v if ":" in v else key for key, v in raised}), len(raised)


def score_unit(task: dict, agents: list, verdicts: dict, salt: str) -> dict:
    given = [(key, verdicts[key]) for r in agents for i in range(len(r["findings"]))
             for key in [finding_id(r, i, salt)]]
    hit = {seed for _, v in given for seed in (v if isinstance(v, list) else [v])}
    (false, false_raised), (real, real_raised) = counted(given, "false"), counted(given, "real")
    return {"seeds": [(d["severity"], d["id"] in hit) for d in task["defects"]],
            "false": false, "false_raised": false_raised, "real": real, "real_raised": real_raised,
            "tokens": {k: sum(r["tokens"][k] for r in agents) for k in TOKEN_KEYS},
            "cost": sum(r["cost_usd"] or 0 for r in agents),
            "unknown_cost": sum(r["cost_usd"] is None for r in agents),
            "wall": max(r["duration_s"] for r in agents),
            "agent_s": sum(r["duration_s"] for r in agents)}


def total(scores: list) -> dict:
    seeds = [s for score in scores for s in score["seeds"]]
    by_severity = {sev: (sum(found for s, found in seeds if s == sev), sum(s == sev for s, _ in seeds))
                   for sev in SEVERITIES if any(s == sev for s, _ in seeds)}
    out = {k: sum(s[k] for s in scores) for k in ("false", "false_raised", "real", "real_raised", "cost", "unknown_cost", "wall",
                                             "agent_s")}
    return dict(out, n=len(scores), found=sum(f for _, f in seeds), seeds=len(seeds), severity=by_severity,
                tokens={k: sum(s["tokens"][k] for s in scores) for k in TOKEN_KEYS})


def groups(tasks: dict) -> list:
    """(label, task names): everything, then by size, then low risk against risk-flagged."""
    out = [("all", set(tasks))]
    for size in sorted({t["size"] for t in tasks.values()}):
        out.append((f"size {size}", {n for n, t in tasks.items() if t["size"] == size}))
    for label, low in (("low risk", True), ("risk-flagged", False)):
        names = {n for n, t in tasks.items() if (t["risk"] == "low") == low}
        if names:
            out.append((label, names))
    return out


def row(arm: str, t: dict) -> str:
    severity = ", ".join(f"{s} {f}/{n}" for s, (f, n) in t["severity"].items()) or "no seeds"
    tok, n = t["tokens"], t["n"]
    cost = f"{t['cost']:.2f}" + (f" (+{t['unknown_cost']} unknown)" if t["unknown_cost"] else "")
    return (f"| {arm} | {t['found']}/{t['seeds']} ({severity}) | {t['false']}/{t['false_raised']} (n={n}) "
            f"| {t['real']}/{t['real_raised']} (n={n}) "
            f"| {tok['in']} / {tok['out']} / {tok['cache']} | {cost} | {t['wall'] / 60:.1f} "
            f"| {t['agent_s'] / 60:.1f} |")


def one_version(records: list) -> str:
    """The model of the runs; refuses results of several models, prompts or task versions."""
    if not all(r.get("kit_hash") for r in records):
        raise Problem("some runs have no kit_hash: an earlier version of this tool stored them; report them with "
                      "that version, or run again into a new --runs directory")
    models = sorted({str(r.get("model")) for r in records})
    versions: dict = {}
    for r in records:
        versions.setdefault("skill", set()).add(r.get("kit_hash"))
        versions.setdefault(r["task"], set()).add(r.get("task_hash"))
        versions.setdefault((r["task"], r["role"]), set()).add(r.get("prompt_hash"))
    if len(models) > 1 or any(len(v) > 1 for v in versions.values()):
        raise Problem(f"these runs mix models, prompts or task versions (models: {', '.join(models)}); "
                      "report one runs directory per version")
    return models[0]


def trouble(records: list) -> str:
    """What the arm columns leave out: undetermined runs with their cost, and denied tool calls."""
    failed = [r for r in records if r["state"] != OK]
    known = sum(r.get("cost_usd") or 0 for r in failed)
    unknown = sum(r.get("cost_usd") is None for r in failed)
    answered = sum(r["state"] == OK and r.get("cost_usd") is None for r in records)
    denied = [r["denials"] for r in records if r.get("denials")]
    return (f"undetermined runs: {len(failed)} (USD {known:.2f} known, {unknown} of unknown cost), "
            f"answered runs of unknown cost: {answered}, "
            f"permission denials: {sum(denied)} in {len(denied)} runs")


def report_text(records: list, verdicts: dict, tasks: dict, salt: str) -> str:
    model = one_version(records)
    units = complete_units(records)
    check_verdicts([r for roles in units.values() for r in roles.values()], verdicts, tasks, salt)
    lines = [f"Model: {model}.",
             "Arms: A = combined; B = combined + cold; C = security, quality, performance, algorithm + cold.",
             "n = task repeats in which all six roles gave a readable answer; totals are over those.",
             "false and unseeded real: distinct issues / times raised."]
    for label, names in groups(tasks):
        keys = [k for k in units if k[0] in names]
        lines += ["", f"### {label}: n={len(keys)} ({len({k[0] for k in keys})} tasks), "
                  f"{trouble([r for r in records if r['task'] in names])}", ""]
        if not keys:
            continue
        lines += ["| arm | seeds found | false | unseeded real | tokens in / out / cache | USD | wall min | agent min |",
                  "|---|---|---|---|---|---|---|---|"]
        for arm, roles in ARMS.items():
            scores = [score_unit(tasks[k[0]], [units[k][r] for r in roles], verdicts, salt) for k in keys]
            lines.append(row(arm, total(scores)))
    return "\n".join(lines)


def cmd_report(args) -> int:
    records = load_runs(args.runs)
    path = args.verdicts or args.runs / "judge" / "verdicts.json"
    if not path.is_file() or not (args.runs / "salt").is_file():
        raise Problem(f"run `judge` first, then write {path}")
    tasks = {name: load_task(name, args.tasks_dir) for name in sorted({r["task"] for r in records})}
    try:
        verdicts = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise Problem(f"{path} is not JSON: {exc}")
    print(report_text(records, verdicts, tasks, salt_of(args.runs)))
    print(f"\nAll calls in spend.jsonl, retries included: USD {Budget(args.runs / 'spend.jsonl', 0, 0).spent():.2f}")
    return 0


# ---------- command line ----------

def cmd_prepare(args) -> int:
    print(prepare(args.task, args.dest, args.tasks_dir))
    return 0


def comma_list(text: str) -> list:
    return [part for part in text.split(",") if part]


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    top.add_argument("--tasks-dir", type=Path, default=TASKS_DIR)
    sub = top.add_subparsers(dest="command", required=True)
    one = sub.add_parser("prepare", help="build the repo a reviewer sees")
    one.add_argument("task")
    one.add_argument("--dest", type=Path)
    one.set_defaults(func=cmd_prepare)
    run = sub.add_parser("run", help="live reviews (costs money)")
    run.add_argument("--tasks", type=comma_list, default=None)
    run.add_argument("--roles", type=comma_list, default=list(ROLES))
    run.add_argument("--repeat", type=int, default=1)
    run.add_argument("--model", required=True)
    run.add_argument("--jobs", type=int, default=1)
    run.add_argument("--max-usd", type=float, required=True, help="total for this --runs directory")
    run.add_argument("--run-usd", type=float, default=1.5, help="cap of one call")
    run.add_argument("--timeout", type=int, default=900)
    run.add_argument("--retry-undetermined", action="store_true")
    run.add_argument("--claude", default="claude")
    run.set_defaults(func=cmd_run)
    judge = sub.add_parser("judge", help="write the role-blind sheet")
    judge.set_defaults(func=cmd_judge)
    report = sub.add_parser("report", help="score the arms from the verdicts")
    report.add_argument("--verdicts", type=Path)
    report.set_defaults(func=cmd_report)
    for p in (run, judge, report):
        p.add_argument("--runs", type=Path, default=DEFAULT_RUNS)
    return top


def main(argv: list | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command == "run" and args.tasks is None:
        args.tasks = task_names(args.tasks_dir)
    try:
        return args.func(args)
    except Problem as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
