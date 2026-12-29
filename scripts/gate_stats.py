#!/usr/bin/env python3
"""Summarise archived gate logs per gate: rows, passes, failures, what the failures named, and elapsed time (#191).

    python3 scripts/gate_stats.py <log or directory> ...      # directories are searched for *.log.md and *gate-log*.md
    python3 scripts/gate_stats.py --by size|risk <...>        # one table per size tier, or with and without a named risk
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
SEPARATOR = r"\s*(?:[/,+&·–-]|and)\s*"
GROUP_RE = re.compile(rf"\b{GATE_TOKEN}(?:{SEPARATOR}{GATE_TOKEN})*\b")
# "not merged" and "0 failed" are not results.
RESULT_RE = re.compile(r"(?<!\bnot )(?<!\bno )(?<!\s\d )(?<!\s\d\d )(?<!\s\d{3} )\b(pass|passed|fail|failed|degrade|checklist|skip|skipped|undetermined|blocked|cleared|"
                       r"merged|done|confirmed|loop ?\d?)\b|"
                       r"(\bn/a\b)", re.I)
RESULT_NAMES = {"passed": "pass", "failed": "fail", "skipped": "skip", "merged": "pass", "done": "pass",
                "confirmed": "pass"}
# A gate named by a row that only says work began or goes on: not a result, and not unreadable either.
PROGRESS_RE = re.compile(r"\b(enter|start|starting|running|dispatched|resumed|draft|written|spawned)\b", re.I)
SERIOUS_WORD, MINOR_WORD = r"(?:blockers?|blocking|critical|crit|majors?|highs?)", r"(?:mediums?|meds?|minors?|lows?)"
# Notations seen in real logs, rewritten to "<n> <word>" before counting.
QUAD_RE = re.compile(r"(?<![\d/.])(\d+)/(\d+)/(\d+)/(\d+)(?![\d/])")          # 0/1/4/5 = C/H/M/L
BMM_RE = re.compile(r"\b(\d+)B\s*/?\s*(\d+)M\s*/?\s*(\d+)m\b")               # 0B/3M/6m = blocker/major/minor
COMPACT_RE = re.compile(r"(?<![\d.])(?<![A-Za-z](?<![BCHML]))(\d+)\s?([CHMLB])(?=\d|\b)")                # 0C0H1M4L, 2H 6M
LETTER_FIRST_RE = re.compile(r"(?<![\w-])(?:[A-Z]-)?([CHML])(\d+)\b")           # H2/M5, and finding ids such as F-H1
LETTERS = {"B": "blocker", "C": "critical", "H": "high", "M": "medium", "L": "low"}
# "0 C/H", "0 Critical/High", "Critical/High 0", "0 High": says there was none.
NONE_RE = re.compile(rf"\b0\s*(?:C/H(?:/M)?|{SERIOUS_WORD}(?:\s*/\s*{SERIOUS_WORD})*|{MINOR_WORD})\b|"
                     rf"\b(?:C/H|{SERIOUS_WORD}(?:\s*/\s*{SERIOUS_WORD})*|{MINOR_WORD})\s*[:=x]?\s*0\b", re.I)


# "size L", "size=`M`", "size: Tier M", "tier S"; "M→L" is the later one. A possessive ("the size's fine") is no size.
SIZE_RE = re.compile(r"\b(?:size|tier)\b(?:[\s:=]|\btier\b)*([SML](?:\s*(?:→|->)\s*[SML])*)\b", re.I)
# "no risk", "risk=auth", "risk flags: none"; "risk-matched" and "risk-based routing" name no risk.
RISK_RE = re.compile(r"\b(?:no|low)[\s-]+risks?\b(?!-)|"
                     r"\brisks?\b(?!-)(?:\s+(?:flags?|review)\b)?(?P<sep>[\s:=]*)(?P<value>not\s+flagged\b|[^\s,;|]+)", re.I)
MARKUP_RE = re.compile(r"\*+|`|[()]|(?<![A-Za-z])[\"']|[\"'](?![A-Za-z])")
NO_RISK = {"none", "no", "low", "—", "-", "[]", "n/a", "null", "not flagged"}
GROUPS = {"size": ("S", "M", "L", "unknown"), "risk": ("named", "none", "unknown")}


@dataclass
class GateStat:
    ran_cycles: set[str] = field(default_factory=set)
    failed_cycles: set[str] = field(default_factory=set)
    results: dict[str, int] = field(default_factory=dict)
    serious: int = 0   # fail rows naming at least one Critical/High/Blocker/Major
    minor: int = 0     # fail rows naming only Medium/Low/Minor
    unstated: int = 0  # fail rows naming no severity
    minutes: list[float] = field(default_factory=list)
    untimed: int = 0   # pass/fail rows without a usable time: same timestamp as the row before, a date alone, a wait

    @property
    def ran(self) -> int:
        """Cycles with a pass or a fail; an `n/a` or `cleared` row alone is not a run."""
        return len(self.ran_cycles)


@dataclass
class Summary:
    gates: dict[str, GateStat] = field(default_factory=lambda: {g: GateStat() for g in GATES})
    logs: int = 0
    empty: list[str] = field(default_factory=list)
    duplicates: list[str] = field(default_factory=list)
    other: int = 0
    unreadable: list[tuple[str, int, str]] = field(default_factory=list)


def expand(group: str) -> list[str]:
    """Gate ids of one group. `G5-G7` is a range over GATES; it leaves out G7b, which the log did not name."""
    out: list[str] = []
    last = 0
    for m in GATE_RE.finditer(group):
        gate = m.group(0)
        if gate in GATES:
            if out and re.search(r"[–-]", group[last:m.start()]):
                between = GATES[GATES.index(out[-1]) + 1:GATES.index(gate)]
                out += [g for g in between if g != "G7b"]
            out.append(gate)
        last = m.end()
    return out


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
    """The worst severity a fail row names: serious (Critical, High, Blocker, Major), minor, or unstated."""
    text = QUAD_RE.sub(r" \1 critical \2 high \3 medium \4 low ", text)
    text = BMM_RE.sub(r" \1 blocker \2 major \3 minor ", text)
    text = LETTER_FIRST_RE.sub(lambda m: f" {m.group(2)} {LETTERS[m.group(1)]} ", text)
    text = COMPACT_RE.sub(lambda m: f" {m.group(1)} {LETTERS[m.group(2)]} ", text)
    text = NONE_RE.sub(" ", text)
    if re.search(rf"\b{SERIOUS_WORD}\b|\b[1-9]\d*\s*C/H\b", text, re.I):
        return "serious"
    return "minor" if re.search(rf"\b{MINOR_WORD}\b", text, re.I) else "unstated"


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
        judged = sorted({g for group, r in results if r in ("pass", "fail") for g in group}, key=GATES.index)
        for group, result in results:
            for gate in group:
                stat = s.gates[gate]
                if result in ("pass", "fail"):
                    stat.ran_cycles.add(name)
                stat.results[result] = stat.results.get(result, 0) + 1
                if result == "fail":
                    stat.failed_cycles.add(name)
                    kind = severity(" ".join(body))
                    setattr(stat, kind, getattr(stat, kind) + 1)
        timed = bool(at and before and at > before and not waiting)
        for gate in judged:
            if timed:
                s.gates[gate].minutes.append((at - before).total_seconds() / 60)
            else:
                s.gates[gate].untimed += 1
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


def risk_said(value: str | None) -> str:
    """One RISK_RE match: "no risk" and "low risk" carry no value."""
    value = " ".join((value or "none").lower().rstrip(".:").split())
    # the whole value first: "n/a" holds a slash of its own, "low/none" is two words
    return "none" if value in NO_RISK or all(w in NO_RISK for w in value.split("/")) else "named"


def read_trait(row: str, by: str) -> str | None:
    """What one row says about the size or the risk, or None."""
    row = MARKUP_RE.sub(" ", row)
    if by == "size":
        found = SIZE_RE.search(row)
        return found.group(1)[-1].upper() if found else None
    found = list(RISK_RE.finditer(row))
    # "risk: x" and "risk=x" state the value; "the risk of x" is prose and counts only as the first mention
    stated = [f for f in found if set(f["sep"] or "") & set(":=")]
    said = [risk_said(f["value"]) for f in stated or found[:1]]
    return ("named" if "named" in said else "none") if said else None


def trait(text: str, by: str) -> str:
    """The size tier, or whether a risk was named, from the latest PREFLIGHT row that says; else `unknown`."""
    value = "unknown"
    for _, cells in rows(text):
        row = " | ".join(cells)
        if re.search("preflight", row, re.I):
            value = read_trait(row, by) or value
    return value


def split_by(texts: dict[str, str], by: str) -> dict[str, Summary]:
    """One summary per group that has logs. Copies are dropped first, so a checkpoint copy cannot count twice."""
    copies = set(summarise(texts).duplicates)
    groups: dict[str, dict[str, str]] = {k: {} for k in GROUPS[by]}
    for name, text in texts.items():
        if name not in copies:
            groups[trait(text, by)][name] = text
    return {k: summarise(v) for k, v in groups.items() if any(rows(t) for t in v.values())}


def render(s: Summary) -> str:
    lines = [f"logs {s.logs} · copies skipped {len(s.duplicates)} · without rows {len(s.empty)} · "
             f"rows without a gate {s.other} · unreadable gate rows {len(s.unreadable)}", "",
             "| gate | cycles that ran it | cycles that failed | pass | fail | other | "
             "fails: C/H · M/L only · unstated | median min | timed rows |", "|---|---|---|---|---|---|---|---|---|"]
    for gate, g in s.gates.items():
        passed, failed = g.results.get("pass", 0), g.results.get("fail", 0)
        median = f"{statistics.median(g.minutes):.0f}" if g.minutes else "—"
        lines.append(f"| {gate} | {g.ran} | {len(g.failed_cycles)} | {passed} | {failed} | "
                     f"{sum(g.results.values()) - passed - failed} | {g.serious} · {g.minor} · {g.unstated} | {median} | "
                     f"{len(g.minutes)} of {len(g.minutes) + g.untimed} |")
    lines += ["", "Minutes run from the previous row, so they hold the stage's work and any wait nobody logged. A row with the",
              "same time as the one before, a date alone, or one right after `parked` is not timed. Gates in one row share the",
              "same time: do not add the column up."]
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
    parser.add_argument("--by", choices=sorted(GROUPS), help="print one table per group instead of one for all logs")
    parser.add_argument("--unreadable", action="store_true", help="list the gate rows that could not be read")
    args = parser.parse_args(argv[1:])
    texts = collect(args.paths)
    s = summarise(texts)
    if args.by:
        print("\n\n".join(f"## {args.by}: {k}\n\n{render(v)}" for k, v in split_by(texts, args.by).items()))
    else:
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
