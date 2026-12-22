#!/usr/bin/env python3
"""Summarise archived gate logs per gate: rows, passes, failures, what the failures named, and elapsed time (#191).

    python3 scripts/gate_stats.py <log or directory> ...      # directories are searched for *.log.md and *gate-log*.md
    python3 scripts/gate_stats.py --unreadable <...>          # also list every row it could not read

Read-only and local: it prints counts, never log text, unless --unreadable is given. The logs are written by hand by
many agents, so column order varies. A row that names a gate but no result it knows is counted as unreadable, never
dropped silently; a row without a gate (stage changes, notes, merges) is counted as `other`.
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

GATES = ("G1", "G2", "G3", "G4", "G5", "G6", "G7", "G7b", "G8", "G9", "G10", "G11", "G12", "G13")
LOG_NAME_RE = re.compile(r"\.log(\.[\w-]+)?\.md$|gate-?log.*\.md$", re.I)
CELL_RE = re.compile(r"(?<!\\)\|")
GATE_TOKEN = r"G\d{1,2}b?"
GATE_RE = re.compile(rf"\b{GATE_TOKEN}\b")
# "G2/G3", "G5,G6", "G5-G7", "G5 · G6": one group sharing the result that follows it.
GROUP_RE = re.compile(rf"\b{GATE_TOKEN}(?:\s*[/,+&·–-]\s*{GATE_TOKEN})*\b")
RESULT_RE = re.compile(r"\b(pass|passed|fail|failed|degrade|checklist|skip|skipped|undetermined|blocked|cleared|"
                       r"merged|done|confirmed|loop ?\d?)\b|"
                       r"(\bn/a\b)", re.I)
RESULT_NAMES = {"passed": "pass", "failed": "fail", "skipped": "skip", "merged": "pass", "done": "pass",
                "confirmed": "pass"}
# A gate named by a row that only says work began or goes on: not a result, and not unreadable either.
PROGRESS_RE = re.compile(r"\b(enter|start|starting|running|dispatched|resumed|draft|written|spawned)\b", re.I)
SERIOUS, MINOR = "blocker|critical|crit|major|high|c|b|h", "medium|minor|low|med|m|l"
COUNT_RE = re.compile(rf"(?<![\w.])(\d+)\s*({SERIOUS}|{MINOR})s?(?=\b|\d)", re.I)
COMPACT_RE = re.compile(r"\b(?:\d+[BCHML]){2,}\b")  # 0C0H1M4L


@dataclass
class GateStat:
    cycles: set[str] = field(default_factory=set)
    failed_cycles: set[str] = field(default_factory=set)
    results: dict[str, int] = field(default_factory=dict)
    serious: int = 0   # fail rows naming at least one Critical/High/Blocker/Major
    minor: int = 0     # fail rows naming only Medium/Low/Minor
    unstated: int = 0  # fail rows naming no severity
    minutes: list[float] = field(default_factory=list)


@dataclass
class Summary:
    gates: dict[str, GateStat] = field(default_factory=lambda: {g: GateStat() for g in GATES})
    logs: int = 0
    empty: list[str] = field(default_factory=list)
    duplicates: list[str] = field(default_factory=list)
    other: int = 0
    unreadable: list[tuple[str, int, str]] = field(default_factory=list)


def expand(group: str) -> list[str]:
    """Gate ids of one group; `G5-G7` is a range over GATES, G7b excluded because the log did not name it."""
    ids = GATE_RE.findall(group)
    if len(ids) == 2 and re.search(r"[–-]", group) and all(i in GATES for i in ids):
        lo, hi = GATES.index(ids[0]), GATES.index(ids[1])
        return [g for g in GATES[lo:hi + 1] if g != "G7b" or "G7b" in ids]
    return [i for i in ids if i in GATES]


def gate_results(cells: list[str]) -> list[tuple[list[str], str]]:
    """(gates, result) pairs of a row. A gate group's result is the first one after it, before the next group; a cell
    holding only the group takes the next cell's leading result."""
    out: list[tuple[list[str], str]] = []
    for n, cell in enumerate(cells[:3]):
        groups = list(GROUP_RE.finditer(cell))
        if not groups or (n and out):
            continue
        for k, group in enumerate(groups):
            end = groups[k + 1].start() if k + 1 < len(groups) else len(cell)
            tail = cell[group.end():end]
            if k + 1 == len(groups) and n + 1 < len(cells):
                tail += " " + cells[n + 1][:40] if not RESULT_RE.search(tail[:60]) else ""
            found = RESULT_RE.search(tail[:80])
            if found:
                name = (found.group(1) or found.group(2)).lower()
                name = "fail" if name.startswith("loop") else RESULT_NAMES.get(name, name)
                out.append((expand(group.group(0)), name))
    return [(g, r) for g, r in out if g]


def severity(text: str) -> str:
    text = COMPACT_RE.sub(lambda m: re.sub(r"([A-Z])", r"\1 ", m.group(0)), text)
    counts = [(int(n), re.fullmatch(SERIOUS, word, re.I) is not None) for n, word in COUNT_RE.findall(text)]
    if any(n and serious for n, serious in counts):
        return "serious"
    return "minor" if any(n for n, _ in counts) else "unstated"


def timestamp(cell: str) -> datetime | None:
    """Aware time of a row; None for a date alone, which cannot give an elapsed time."""
    if "T" not in cell:
        return None
    try:
        at = datetime.fromisoformat(cell.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def rows(text: str) -> list[tuple[int, list[str]]]:
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("|"):
            cells = [c.strip() for c in CELL_RE.split(line.strip())[1:]]
            if cells and cells[-1] == "":
                cells.pop()
            if len(cells) > 1 and not all(re.fullmatch(r":?-+:?", c) for c in cells) and re.match(r"\d{4}-", cells[0]):
                out.append((number, cells))
    return out


def add_log(s: Summary, name: str, text: str) -> None:
    parsed = rows(text)
    if not parsed:
        s.empty.append(name)
        return
    s.logs += 1
    before, waiting = None, False
    for number, cells in parsed:
        at, body = timestamp(cells[0]), cells[1:]
        results = gate_results(body)
        if not results:
            text = " ".join(body[:2])
            if GATE_RE.search(text) and not PROGRESS_RE.search(" ".join(body[:3])):
                s.unreadable.append((name, number, " | ".join(cells)[:160]))
            else:
                s.other += 1
        gates = sorted({g for group, _ in results for g in group}, key=GATES.index)
        for group, result in results:
            for gate in group:
                stat = s.gates[gate]
                stat.cycles.add(name)
                stat.results[result] = stat.results.get(result, 0) + 1
                if result == "fail":
                    stat.failed_cycles.add(name)
                    kind = severity(" ".join(body))
                    setattr(stat, kind, getattr(stat, kind) + 1)
        if at and before and at > before and gates and not waiting:
            for gate in gates:
                s.gates[gate].minutes.append((at - before).total_seconds() / 60)
        waiting = bool(re.search(r"\bpark", " ".join(body[:3]), re.I))
        before = at or before


def summarise(texts: dict[str, str]) -> Summary:
    """A log whose rows all appear in another (a checkpoint copy) is counted once."""
    s = Summary()
    sets = {n: {" | ".join(c) for _, c in rows(t)} for n, t in texts.items()}
    kept: list[str] = []
    for name in sorted(texts, key=lambda n: (-len(sets[n]), n)):
        if sets[name] and any(sets[name] <= sets[k] for k in kept):
            s.duplicates.append(name)
        else:
            kept.append(name)
    for name in sorted(kept):
        add_log(s, name, texts[name])
    return s


def render(s: Summary) -> str:
    lines = [f"logs {s.logs} · copies skipped {len(s.duplicates)} · without rows {len(s.empty)} · "
             f"rows without a gate {s.other} · unreadable gate rows {len(s.unreadable)}", "",
             "| gate | cycles | cycles that failed | pass | fail | other | fails: C/H · M/L only · unstated | "
             "median min | max min |", "|---|---|---|---|---|---|---|---|---|"]
    for gate, g in s.gates.items():
        passed, failed = g.results.get("pass", 0), g.results.get("fail", 0)
        middle = f"{statistics.median(g.minutes):.0f} | {max(g.minutes):.0f}" if g.minutes else "— | —"
        lines.append(f"| {gate} | {len(g.cycles)} | {len(g.failed_cycles)} | {passed} | {failed} | "
                     f"{sum(g.results.values()) - passed - failed} | {g.serious} · {g.minor} · {g.unstated} | {middle} |")
    lines += ["", "Minutes run from the previous row to the gate's row, so they include the work and any unmarked wait;",
              "gates recorded in one row share the same time. Do not add the columns up."]
    return "\n".join(lines)


def collect(paths: list[str]) -> dict[str, str]:
    files: set[Path] = set()
    for raw in paths:
        path = Path(raw).expanduser()
        if not path.exists():
            raise SystemExit(f"no such file or directory: {raw}")
        files.update([path] if path.is_file() else (p for p in path.rglob("*.md") if LOG_NAME_RE.search(p.name)))
    return {p.resolve().as_posix(): p.read_text(encoding="utf-8", errors="replace") for p in files}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Summarise archived ship-cycle gate logs per gate.")
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--unreadable", action="store_true", help="list the gate rows that could not be read")
    args = parser.parse_args(argv[1:])
    s = summarise(collect(args.paths))
    print(render(s))
    if args.unreadable:
        for name, number, text in s.unreadable:
            print(f"unreadable {name}:{number}: {text}")
        for name in s.empty:
            print(f"no rows    {name}")
    return 0 if s.logs else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv))
