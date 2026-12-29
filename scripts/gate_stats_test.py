#!/usr/bin/env python3
"""Behaviour test of scripts/gate_stats.py on small synthetic logs. Exit 0 when every check holds."""
import contextlib
import io
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_stats as g  # noqa: E402

HEAD = "| at (UTC) | stage | gate | result | evidence |\n|---|---|---|---|---|\n"
KIT = HEAD + """\
| 2026-01-01T09:00:00Z | sc-brainstorm | — | enter | PREFLIGHT |
| 2026-01-01T09:20:00Z | sc-design | G2/G3 | fail (loop 1/3) | critic round 1 · full · 3 open (1 High, 2 Low) |
| 2026-01-01T09:50:00Z | sc-design | G2/G3 | pass | critic round 2 · delta · 0 open |
| 2026-01-01T10:00:00Z | parked | — | parked | waiting for the owner |
| 2026-01-02T10:00:00Z | sc-implement | G5 | pass | build ok |
| 2026-01-02T10:10:00Z | sc-review | G8 | enter | lenses |
| 2026-01-02T10:15:00Z | sc-review | G8 | shrug | a result nobody defined |
"""
LOOSE = """\
| 2026-01-03T09:00+09:00 | gate | G5,G6 pass @abc tree 12; G7 n/a: none; G7b checklist |
| 2026-01-03T09:10+09:00 | gate | G8 loop 1/3 — 0C0H1M4L |
| 2026-01-03T09:20+09:00 | G5-G7 | pass | junit 10/0 |
| 2026-01-03 | G13 | merged | squash \\| teardown |
"""


SEVERITIES = {
    "H2/M5/L11": "serious", "cold H1 M3 L4": "serious", "r1 cold 0/1/4/5": "serious", "N1 High": "serious",
    "High x1": "serious", "0B/3M/6m": "serious", "F-H1 confirmed": "serious", "5 High (cold) + Mediums": "serious",
    "22 open (1 blocker, 7 major)": "serious", "2 majors": "serious", "1 Critical": "serious", "1C": "serious",
    "0/0/3/7": "minor", "0B/0M/8m": "minor", "10 Lows": "minor", "0 C/H, 2 M (cold) + Lows": "minor",
    "0 Critical/High; Mediums to fix": "minor", "Critical/High 0 · 4 Medium": "minor", "0 High, 1 Low": "minor",
    "2 new failures: RateLimitTest#burst": "unstated", "junit 3089/0/0": "unstated",
}
RESULTS = [
    (["gate", "issues/merge/G13 not done"], []), (["G12", "not merged"], []), (["G9", "not passed"], []),
    (["G5", "0 failed, pass"], [(["G5"], "pass")]), (["G6", "failed"], [(["G6"], "fail")]), (["G8 r1 fail", "0/1/0/2"], [(["G8"], "fail")]),
    (["sc-qa", "G9", "skipped"], [(["G9"], "skip")]), (["G8", "cleared"], [(["G8"], "cleared")]),
    (["G7", "blocked"], [(["G7"], "blocked")]), (["G4/G5-G7", "pass"], [(["G4", "G5", "G6", "G7"], "pass")]),
    (["G5 and G6", "pass"], [(["G5", "G6"], "pass")]), (["G8", "pass", "G9 failed later"], [(["G8"], "pass")]),
]


def check(name: str, got: object, want: object) -> bool:
    print(f"{'ok  ' if got == want else 'FAIL'} {name}" + ("" if got == want else f": got {got!r}, want {want!r}"))
    return got == want


def main() -> int:
    s = g.summarise({"kit": KIT, "copy": KIT.rsplit("\n", 3)[0] + "\n", "loose": LOOSE, "empty": "# notes\n"})
    stat = s.gates
    held = [
        check("a log contained in another is counted once", (s.logs, s.duplicates, s.empty), (2, ["copy"], ["empty"])),
        check("a grouped row counts for each gate", (stat["G2"].results, stat["G3"].results),
              ({"fail": 1, "pass": 1}, {"fail": 1, "pass": 1})),
        check("a failure naming a High is serious", (stat["G3"].serious, stat["G3"].minor), (1, 0)),
        check("0C0H1M4L is a minor failure", (stat["G8"].results, stat["G8"].serious, stat["G8"].minor),
              ({"fail": 1}, 0, 1)),
        check("time runs from the previous row", stat["G3"].minutes, [20.0, 30.0]),
        check("time after a parked row is not counted", 1440.0 in stat["G5"].minutes, False),
        check("one cell can hold several results", (stat["G7"].results, stat["G7b"].results),
              ({"n/a": 1, "pass": 1}, {"checklist": 1})),
        check("a range does not claim a gate it did not name", stat["G7b"].results.get("pass"), None),
        check("merged is G13's pass, and a date alone gives no time", (stat["G13"].results, stat["G13"].minutes),
              ({"pass": 1}, [])),
        check("an unknown result is reported, a stage entry is not", [(n, i) for n, i, _ in s.unreadable], [("kit", 9)]),
    ]
    for text, want in SEVERITIES.items():
        held.append(check(f"severity of {text!r}", g.severity(text), want))
    for cells, want in RESULTS:
        held.append(check(f"results of {cells!r}", g.gate_results(cells), want))
    for evidence, want in {
        "PREFLIGHT: size M, nature backend, risk auth": ("M", "named"), "PREFLIGHT done: size=L; nature=docs; risk=none": ("L", "none"),
        "PREFLIGHT · tier `S` · risk: —": ("S", "none"), "PREFLIGHT": ("unknown", "unknown"),
        "PREFLIGHT: size Large, risk []": ("unknown", "none"), "PREFLIGHT: size M (risk contract)": ("M", "named"),
    }.items():
        log = HEAD + f"| 2026-01-01T09:00:00Z | sc-brainstorm | — | enter | {evidence} |\n"
        held.append(check(f"size and risk of {evidence!r}", (g.trait(log, "size"), g.trait(log, "risk")), want))
    late = HEAD + "| 2026-01-01T09:00:00Z | sc-review | G8 | fail | a size L list, risk of overflow |\n"
    held.append(check("size and risk are read from the PREFLIGHT row only", (g.trait(late, "size"), g.trait(late, "risk")), ("unknown", "unknown")))
    for evidence, want in {
        "size M, risk: **none**": ("M", "none"), "size: **M**; risk (none)": ("M", "none"),
        "no risk flags, size S": ("S", "none"), "risk-based routing, size L": ("L", "unknown"),
        "the size's fine": ("unknown", "unknown"), "size M→L, risk none:": ("L", "none"),
        "risk: low/none": ("unknown", "none"), "tier M; no risk": ("M", "none"), "size: Tier M": ("M", "unknown"),
        'risk: "none"': ("unknown", "none"), "risk flags: none; size `L`": ("L", "none"),
        "risk-matched lenses, risk=auth": ("unknown", "named"),
        "risk: n/a": ("unknown", "none"), "risk=N/A.": ("unknown", "none"), "risk review: none": ("unknown", "none"),
        "risks: not flagged": ("unknown", "none"), "size S, low risk change": ("S", "none"),
        "low-risk change": ("unknown", "none"),
        "low risk; risk=migration": ("unknown", "named"), "low risk refactor, risk: auth": ("unknown", "named"),
        "no schema change, low risk; risk flags: auth": ("unknown", "named"),
        "low-risk path only \\| risk=security": ("unknown", "named"), "low risk; risk: none": ("unknown", "none"),
        "risk: none; risk lenses not spawned": ("unknown", "none"), "risk: none. Lowers the risk of regressions": ("unknown", "none"),
        "no risk flags; risk lens skipped": ("unknown", "none"), "risk none (docs only); risk upgrades: none": ("unknown", "none"),
        "low risk, main risk is flakiness": ("unknown", "none"), "risk: n/a; risk review skipped": ("unknown", "none"),
    }.items():
        log = HEAD + f"| 2026-01-01T09:00:00Z | PREFLIGHT | — | enter | {evidence} |\n"
        held.append(check(f"size and risk of {evidence!r}", (g.trait(log, "size"), g.trait(log, "risk")), want))
    again = (HEAD + "| 2026-01-01T09:00:00Z | preflight | — | enter | size M, risk none |\n"
             + "| 2026-01-01T10:00:00Z | PreFlight | — | enter | re-run: size L |\n")
    held.append(check("the latest PREFLIGHT row that says wins", (g.trait(again, "size"), g.trait(again, "risk")), ("L", "none")))
    split = g.split_by({"a": KIT.replace("PREFLIGHT", "PREFLIGHT: size S"), "b": LOOSE}, "size")
    held.append(check("logs are split by size", {k: (v.logs, v.gates["G8"].results) for k, v in split.items()},
                      {"S": (1, {}), "unknown": (1, {"fail": 1})}))
    held.append(check("an escaped pipe stays in its cell", g.rows("| 2026-01-01 | G8 | pass | a \\| b |\n")[0][1][3], "a \\| b"))
    with tempfile.TemporaryDirectory(prefix="gate stats ") as tmp:
        folder = Path(tmp) / "archive"
        folder.mkdir()
        (folder / "feat-x.log.md").write_text(KIT + "| 2026-01-02T11:00:00Z | sc-qa | G9 | pass | 확인 완료 — ok |\n", encoding="utf-8")
        (folder / "catalog.md").write_text(LOOSE, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = g.main(["gate_stats.py", str(folder)])
        text = out.getvalue()
        held += [
            check("a directory run reads only gate logs", (code, text.startswith("logs 1 ")), (0, True)),
            check("the table shows runs, fails and timed rows",
                  "| G3 | 1 | 1 | 1 | 1 | 0 | 1 · 0 · 0 | 25 | 2 of 2 |" in text, True),
            check("default output carries no log text", any(w in text for w in ("확인", "feat-x", "critic")), False),
        ]
        with contextlib.redirect_stdout(out):
            g.main(["gate_stats.py", "--unreadable", str(folder)])
        held.append(check("--unreadable lists the row", "feat-x.log.md:9: " in out.getvalue(), True))
    return 0 if all(held) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
