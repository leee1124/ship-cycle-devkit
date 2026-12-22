#!/usr/bin/env python3
"""Behaviour test of scripts/gate_stats.py on small synthetic logs. Exit 0 when every check holds."""
import sys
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
    return 0 if all(held) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
