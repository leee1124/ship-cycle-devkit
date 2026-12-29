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
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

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

# Read, Grep and Glob need no rule: inside the working directory they are allowed, outside it a prompt
# would be needed and nobody answers it, so the reviewer cannot reach this checkout.
TOOLS = "Read,Grep,Glob,Bash"
ALLOWED = ("Bash(git diff:*)", "Bash(git log:*)", "Bash(git show:*)", "Bash(python3 -m unittest:*)")
KEPT_CLAUDE_ENV = ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK",
                   "CLAUDE_CODE_USE_VERTEX")

PREAMBLE = """You are reviewing the latest commit of the repository in the current directory (`git diff HEAD~1 HEAD`).
Your role: {role} reviewer. Read the code before you judge it. Do not change any file. The shell allows only
`git diff`, `git log`, `git show` and `python3 -m unittest`; read files with the file tools.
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


def build_prompt(role: str, task: dict, skill: str) -> str:
    lenses = SPEC_LENSES if role == "combined" else (role,)
    parts = [PREAMBLE.format(role=role)]
    if role != "cold":
        parts.append(spec_block(task))
    parts.append(section(skill, "Every review checks"))
    parts.append("## Your lenses\n" + "\n".join(lens_bullet(skill, lens) for lens in lenses))
    parts.append(section(skill, "Output & severity discipline"))
    parts.append(ANSWER)
    return "\n\n".join(parts)


# ---------- prepare ----------

def git(repo: Path, *args: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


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


# ---------- run ----------

def command_of(claude: str) -> list:
    return [sys.executable, claude] if claude.endswith(".py") else [claude]


def claude_args(claude: str, prompt: str, model: str, cap: float) -> list:
    return command_of(claude) + [
        "-p", prompt, "--model", model, "--setting-sources", "project", "--strict-mcp-config",
        "--disable-slash-commands", "--output-format", "json", "--max-budget-usd", f"{cap:.2f}",
        "--permission-prompts", "none", "--tools", TOOLS, "--allowedTools", *ALLOWED]


def child_env() -> dict:
    """The operator's environment without what a surrounding Claude session added."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE") or k in KEPT_CLAUDE_ENV}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def parse_findings(answer: str) -> list | None:
    """The findings of the last json block, or None when there is no readable one."""
    blocks = re.findall(r"```json\s*\n(.*?)```", answer, re.S)
    if not blocks:
        return None
    try:
        findings = json.loads(blocks[-1])["findings"]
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
    return {name: sum(u.get(k, 0) for u in per_model for k in group) for name, group in zip(TOKEN_KEYS, keys)}


def read_outcome(stdout: str, returncode: int) -> dict:
    """What one `claude -p` call left behind. Anything doubtful is undetermined, never zero findings."""
    try:
        out = json.loads(stdout)
        assert isinstance(out, dict)
    except (ValueError, AssertionError):
        return {"state": UNDETERMINED, "reason": f"no JSON result (exit {returncode})"}
    record = {"cost_usd": out.get("total_cost_usd"), "duration_s": out.get("duration_ms", 0) / 1000,
              "tokens": token_counts(out), "session_id": out.get("session_id"),
              "models_used": sorted(out.get("modelUsage") or {}), "answer": out.get("result") or "",
              "denials": len(out.get("permission_denials") or [])}
    findings = parse_findings(record["answer"])
    if returncode != 0 or out.get("is_error") or out.get("subtype") != "success":
        return dict(record, state=UNDETERMINED, reason=f"{out.get('subtype')} (exit {returncode})")
    if findings is None:
        return dict(record, state=UNDETERMINED, reason="no readable findings block")
    return dict(record, state=OK, findings=findings)


def execute(claude: str, prompt: str, model: str, cap: float, task: str, tasks_dir: Path, timeout: int) -> dict:
    repo = prepare(task, tasks_dir=tasks_dir)
    try:
        done = subprocess.run(claude_args(claude, prompt, model, cap), cwd=repo, env=child_env(), text=True,
                              encoding="utf-8", capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
        return dict(read_outcome(done.stdout, done.returncode), stderr=done.stderr[-2000:])
    except subprocess.TimeoutExpired:
        return {"state": UNDETERMINED, "reason": f"timeout after {timeout}s"}
    except OSError as exc:
        return {"state": UNDETERMINED, "reason": f"could not start: {exc}", "cost_usd": 0}
    finally:
        shutil.rmtree(repo.parent, ignore_errors=True)


class Budget:
    """Total spend across resumes, kept in spend.jsonl. A call reserves its cap before it starts."""

    def __init__(self, ledger: Path, limit: float, per_run: float):
        self.ledger, self.limit, self.per_run = ledger, limit, per_run
        self.reserved = 0.0
        self.lock = threading.Lock()

    def spent(self) -> float:
        if not self.ledger.is_file():
            return 0.0
        return sum(json.loads(line)["usd"] for line in self.ledger.read_text(encoding="utf-8").splitlines())

    def reserve(self) -> float | None:
        with self.lock:
            cap = min(self.per_run, self.limit - self.spent() - self.reserved)
            if cap < MIN_RUN_USD:
                return None
            self.reserved += cap
            return cap

    def settle(self, name: str, cap: float, cost: float | None) -> None:
        """An unknown cost counts as the whole cap."""
        with self.lock:
            self.reserved -= cap
            with self.ledger.open("a", encoding="utf-8") as out:
                out.write(json.dumps({"run": name, "usd": cap if cost is None else cost}) + "\n")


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


def run_one(unit: tuple, args, runs: Path, budget: Budget, skill: str) -> str:
    task, role, repeat = unit
    name = run_name(*unit)
    cap = budget.reserve()
    if cap is None:
        return f"{name}: not started, --max-usd reached"
    meta = load_task(task, args.tasks_dir)
    record = {"task": task, "role": role, "repeat": repeat, "model": args.model, "cap_usd": cap}
    try:
        record.update(execute(args.claude, build_prompt(role, meta, skill), args.model, cap, task,
                              args.tasks_dir, args.timeout))
    finally:
        budget.settle(name, cap, record.get("cost_usd"))
    write_json(runs / f"{name}.json", record)
    return f"{name}: {record['state']} {record.get('reason', '')} ${record.get('cost_usd') or 0:.2f}"


def cmd_run(args) -> int:
    runs = args.runs
    if inside_checkout(runs.resolve()):
        raise Problem("--runs must lie outside every git checkout")
    unknown = sorted(set(args.roles) - set(ROLES))
    if unknown:
        raise Problem(f"unknown roles: {', '.join(unknown)}")
    skill = SKILL.read_text(encoding="utf-8")
    for task in args.tasks:
        load_task(task, args.tasks_dir)
    runs.mkdir(parents=True, exist_ok=True)
    budget = Budget(runs / "spend.jsonl", args.max_usd, args.run_usd)
    todo = pending(runs, args.tasks, args.roles, args.repeat, args.retry_undetermined)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for line in pool.map(lambda unit: run_one(unit, args, runs, budget, skill), todo):
            print(line, flush=True)
    print(f"spent in this runs directory: ${budget.spent():.2f}")
    return 0


# ---------- judge ----------

def load_runs(runs: Path) -> list:
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(runs.glob("*__r*.json"))]
    if not records:
        raise Problem(f"no runs in {runs}")
    return records


def finding_id(record: dict, index: int) -> str:
    """Stable across sheets, so verdicts survive new runs, and says nothing about the role."""
    seed = f"{run_name(record['task'], record['role'], record['repeat'])}#{index}"
    return "F" + hashlib.sha256(seed.encode()).hexdigest()[:10]


def sheet_of(records: list, tasks_dir: Path, rng: random.Random) -> dict:
    findings = [dict({k: f.get(k) for k in ("file", "line", "severity", "title", "why")},
                     id=finding_id(r, i), task=r["task"])
                for r in records if r["state"] == OK for i, f in enumerate(r["findings"])]
    rng.shuffle(findings)
    tasks = {name: load_task(name, tasks_dir) for name in sorted({f["task"] for f in findings})}
    how = ("For each finding id give one verdict: a seed id of its task when it names that defect; `real` when "
           "it is true but not seeded (`real:<label>` with one label for repeats of the same issue); else "
           "`false`. Check the code. Write {\"<finding id>\": \"<verdict>\"} to verdicts.json.")
    return {"instructions": how, "tasks": tasks, "findings": findings}


def cmd_judge(args) -> int:
    sheet = sheet_of(load_runs(args.runs), args.tasks_dir, random.SystemRandom())
    write_json(args.runs / "sheet.json", sheet)
    print(f"{len(sheet['findings'])} findings -> {args.runs / 'sheet.json'}")
    return 0


def check_verdicts(records: list, verdicts: dict, tasks: dict) -> None:
    missing, wrong = [], []
    for r in records:
        seeds = {d["id"] for d in tasks[r["task"]]["defects"]}
        for i in range(len(r.get("findings", []))):
            key = finding_id(r, i)
            verdict = verdicts.get(key)
            if verdict is None:
                missing.append(key)
            elif not (verdict in seeds or verdict in ("real", "false") or str(verdict).startswith("real:")):
                wrong.append(f"{key}={verdict}")
    if missing or wrong:
        raise Problem(f"verdicts missing: {missing}; not a seed of the task, `real` or `false`: {wrong}")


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


def real_key(key: str, verdict: str) -> str:
    return verdict if verdict.startswith("real:") else key


def score_unit(task: dict, agents: list, verdicts: dict) -> dict:
    given = [(finding_id(r, i), verdicts[finding_id(r, i)]) for r in agents for i in range(len(r["findings"]))]
    hit = {v for _, v in given}
    return {"seeds": [(d["severity"], d["id"] in hit) for d in task["defects"]],
            "false": sum(v == "false" for _, v in given),
            "real": len({real_key(k, v) for k, v in given if v.startswith("real")}),
            "tokens": {k: sum(r["tokens"][k] for r in agents) for k in TOKEN_KEYS},
            "cost": sum(r["cost_usd"] or 0 for r in agents),
            "wall": max(r["duration_s"] for r in agents),
            "agent_s": sum(r["duration_s"] for r in agents)}


def total(scores: list) -> dict:
    seeds = [s for score in scores for s in score["seeds"]]
    by_severity = {sev: (sum(found for s, found in seeds if s == sev), sum(s == sev for s, _ in seeds))
                   for sev in SEVERITIES if any(s == sev for s, _ in seeds)}
    out = {k: sum(s[k] for s in scores) for k in ("false", "real", "cost", "wall", "agent_s")}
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
    return (f"| {arm} | {t['found']}/{t['seeds']} ({severity}) | {t['false']} (n={n}) | {t['real']} (n={n}) "
            f"| {tok['in']} / {tok['out']} / {tok['cache']} | {t['cost']:.2f} | {t['wall'] / 60:.1f} "
            f"| {t['agent_s'] / 60:.1f} |")


def report_text(records: list, verdicts: dict, tasks: dict) -> str:
    units = complete_units(records)
    check_verdicts([r for roles in units.values() for r in roles.values()], verdicts, tasks)
    lines = ["Arms: A = combined; B = combined + cold; C = security, quality, performance, algorithm + cold.",
             "n = task repeats in which all six roles gave a readable answer; totals are over those."]
    for label, names in groups(tasks):
        keys = [k for k in units if k[0] in names]
        lost = sum(r["state"] != OK for r in records if r["task"] in names)
        lines += ["", f"### {label}: n={len(keys)} ({len({k[0] for k in keys})} tasks), undetermined runs: {lost}", ""]
        if not keys:
            continue
        lines += ["| arm | seeds found | false | unseeded real | tokens in / out / cache | USD | wall min | agent min |",
                  "|---|---|---|---|---|---|---|---|"]
        for arm, roles in ARMS.items():
            scores = [score_unit(tasks[k[0]], [units[k][r] for r in roles], verdicts) for k in keys]
            lines.append(row(arm, total(scores)))
    return "\n".join(lines)


def cmd_report(args) -> int:
    records = load_runs(args.runs)
    path = args.verdicts or args.runs / "verdicts.json"
    if not path.is_file():
        raise Problem(f"no verdicts file: {path}")
    tasks = {name: load_task(name, args.tasks_dir) for name in sorted({r["task"] for r in records})}
    print(report_text(records, json.loads(path.read_text(encoding="utf-8")), tasks))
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
