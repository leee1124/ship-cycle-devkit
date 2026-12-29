#!/usr/bin/env python3
"""Behaviour test for scripts/cycle-state.cjs (#196, #202): one call writes the state and the gate-log row together,
a refused call writes neither, and `check` names every gate where the two disagree. Stdlib only; needs `node`."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "cycle-state.cjs"
HEADER = ("<!-- ship-cycle gate log · branch: feat/x · goal: g -->\n| at (UTC) | stage | gate | result | evidence |\n"
          "|---|---|---|---|---|\n")


class Cycle:
    def __init__(self, root: Path, log: bool = True, **state: object) -> None:
        self.dir = root / "a repo" / ".claude" / "ship-cycle"
        self.dir.mkdir(parents=True)
        self.state_path, self.log_path = self.dir / "feat-x.json", self.dir / "feat-x.log.md"
        base = {"branch": "feat/x", "stage": "sc-implement", "gates": {"G1": "pass"}, "loops": {}, "keep": {"a": 1}}
        self.state_path.write_text(json.dumps({**base, **state}), encoding="utf-8")
        if log:
            self.log_path.write_text(HEADER + "| 2026-01-01T00:00:00Z | sc-brainstorm | G1 | pass | c.md |\n",
                                     encoding="utf-8")

    def run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["node", str(SCRIPT), args[0], "--state", str(self.state_path), *args[1:]],
                              capture_output=True, text=True, encoding="utf-8", timeout=20,
                              env={**os.environ, "SHIP_CYCLE_LOCK_WAIT_MS": "3000"})

    def ok(self, *args: str) -> str:
        p = self.run(*args)
        assert p.returncode == 0, f"{args}: exit {p.returncode}: {p.stderr}"
        return p.stdout

    def refused(self, *args: str, says: str = "") -> None:
        before = self.snapshot()
        p = self.run(*args)
        assert p.returncode == 2, f"{args}: expected exit 2, got {p.returncode}"
        assert says in p.stderr, f"{args}: {says!r} not in {p.stderr!r}"
        assert self.snapshot() == before, f"{args}: a refused call changed a file"

    def snapshot(self) -> tuple:
        return tuple(p.read_bytes() if p.exists() else None for p in (self.state_path, self.log_path))

    @property
    def state(self) -> dict:
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    @property
    def last(self) -> str:
        return self.log_path.read_text(encoding="utf-8").splitlines()[-1].split(" | ", 1)[1]


def test_pass_writes_both(root):
    c = Cycle(root)
    c.ok("gate", "--gate", "G6", "--result", "pass", "--tree", "4b1e", "--evidence", "coverage 84%")
    assert c.state["gates"]["G6"] == "pass" and c.state["gateTrees"]["G6"] == "4b1e", c.state
    assert c.state["keep"] == {"a": 1}, "an unrelated field was lost"
    assert c.last == "sc-implement | G6 | pass | coverage 84% · tree 4b1e |", c.last


def test_fail_counts_the_loop(root):
    c = Cycle(root, loops={"G6": 1}, gateTrees={"G6": "old"})
    c.ok("gate", "--gate", "G6", "--result", "fail", "--tree", "t2", "--evidence", "2 failures")
    assert c.state["loops"]["G6"] == 2 and c.state["gateTrees"]["G6"] == "t2", c.state
    assert c.last == "sc-implement | G6 | fail (loop 2/3) | 2 failures · tree t2 |", c.last
    c.ok("gate", "--gate", "G6", "--result", "fail", "--tree", "t2", "--loop", "keep", "--evidence", "x")
    assert c.state["loops"]["G6"] == 2 and "fail (loop 2/3)" in c.last, c.last


def test_late_gates_fail_bare(root):
    c = Cycle(root, stage="sc-ship", loops={"G12": 3})
    c.ok("gate", "--gate", "G11", "--result", "fail", "--evidence", "x")
    assert c.state["loops"] == {"G12": 3} and "| G11 | fail | x |" in c.last, c.last
    c.ok("gate", "--gate", "G12", "--result", "fail", "--loop", "keep")
    assert "fail (loop 3/3)" in c.last and c.state["loops"]["G12"] == 3, c.last


def test_not_applicable_keeps_its_tree(root):
    c = Cycle(root, gateTrees={"G9": "old"})
    c.ok("gate", "--gate", "G9", "--result", "n/a: Tier S — no UI", "--tree", "t3")
    assert c.state["gateTrees"]["G9"] == "t3"
    c.ok("gate", "--gate", "G9", "--result", "n/a: no config")
    assert "G9" not in c.state["gateTrees"], "a tree of an earlier result was kept"


def test_combined_design_key_is_split_first(root):
    c = Cycle(root, stage="sc-design", gates={"G1": "pass", "G2/G3": "pass"}, loops={"G2/G3": 2})
    c.ok("gate", "--gate", "G2/G3", "--result", "fail", "--evidence", "2 open")
    assert c.state["gates"] == {"G1": "pass", "G2": "fail", "G3": "fail"}, c.state
    assert c.state["loops"]["G3"] == 3 and "G2/G3" not in c.state["loops"] and "loop 3/3" in c.last, c.state


def test_parallel_calls_lose_nothing(root):
    c = Cycle(root)
    gates = ["G5", "G6", "G7", "G7b", "G8", "G9"]
    runs = [subprocess.Popen(["node", str(SCRIPT), "gate", "--state", str(c.state_path), "--gate", g, "--result", "pass",
                              "--tree", "t"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) for g in gates]
    assert [r.wait(20) for r in runs] == [0] * 6, [r.stderr.read() for r in runs]
    assert set(gates) <= set(c.state["gates"]), c.state["gates"]
    assert not list(c.dir.glob("*.lock")) and "match" in c.ok("check")


def test_a_left_over_lock_is_reported_not_stolen(root):
    c = Cycle(root)
    lock = c.dir / "feat-x.json.lock"
    lock.write_text("1", encoding="utf-8")
    c.refused("gate", "--gate", "G1", "--result", "pass", says="lock")
    assert lock.exists()


def test_design_pair(root):
    c = Cycle(root, stage="sc-design")
    c.ok("gate", "--gate", "G2/G3", "--result", "n/a: route — a|b\nc")
    assert c.state["gates"]["G2"] == c.state["gates"]["G3"] == "n/a: route — a|b\nc", c.state
    assert c.last == "sc-design | G2/G3 | n/a: route — a\\|b c | — |", c.last


def test_cell_is_cut_before_escaping(root):
    c = Cycle(root)
    c.ok("gate", "--gate", "G5", "--result", "checklist", "--tree", "t", "--evidence", "|" * 300)
    cell = c.last.split(" | ")[-1]
    assert cell == "\\|" * 199 + "… |", cell[-20:]


def test_refusals(root):
    c = Cycle(root)
    c.refused("gate", "--gate", "G99", "--result", "pass", says="G99")
    c.refused("gate", "--gate", "G6", "--result", "green", says="green")
    c.refused("gate", "--gate", "G6", "--result", "n/a", says="reason")
    c.refused("gate", "--gate", "G6", "--result", "pass", says="--tree")
    c.refused("gate", "--gate", "G6", "--result", "fail", says="--tree")
    c.refused("gate", "--gate", "G6", "--result", "pass", "--tree", "t", "--evidnce", "x", says="--evidnce")
    c.refused("stage", "--to", "sc-deploy", says="sc-deploy")
    c.state_path.write_text("{broken", encoding="utf-8")
    c.refused("gate", "--gate", "G1", "--result", "pass", says="JSON")


def test_missing_log(root):
    c = Cycle(root, log=False)
    c.refused("gate", "--gate", "G1", "--result", "pass", says="gate log")


def test_stage_and_clear_and_route(root):
    c = Cycle(root, gates={"G1": "pass", "G8": "pass"}, gateTrees={"G8": "t"}, loops={"G8": 2})
    c.ok("stage", "--to", "sc-review", "--evidence", "G5-G7 pass")
    assert c.state["stage"] == "sc-review" and c.last == "sc-review | — | enter | G5-G7 pass |", c.last
    c.ok("clear", "--gate", "G8", "--evidence", "tree changed")
    assert "G8" not in c.state["gates"] and "G8" not in c.state["gateTrees"] and c.state["loops"]["G8"] == 2
    assert c.last == "sc-review | G8 | cleared | tree changed |", c.last
    c.ok("route", "--result", "grew", "--evidence", "stages.sc-design: run")
    assert c.last == "sc-review | route | grew | stages.sc-design: run |", c.last


def test_check(root):
    c = Cycle(root)
    assert "match" in c.ok("check")
    c.ok("gate", "--gate", "G4", "--result", "pass", "--evidence", "red seen")
    s = c.state
    s["gates"].pop("G4")
    s["gates"]["G5"] = "pass"
    s["gates"]["G1"] = "fail"
    c.state_path.write_text(json.dumps(s), encoding="utf-8")
    p = c.run("check")
    assert p.returncode == 1, p.returncode
    for line in ("G1: state fail, log pass", "G4: state -, log pass", "G5: state pass, log -"):
        assert line in p.stdout, p.stdout


def test_check_ignores_rows_that_are_not_gates(root):
    c = Cycle(root, gates={"G1": "pass", "G12": "pass"})
    with c.log_path.open("a", encoding="utf-8") as f:
        f.write("| 2026-01-01T00:00:01Z | sc-ship | G12 | pass | a \\| b |\n"
                "| 2026-01-01T00:00:02Z | sc-ship | G12 | deferred: x | releaseChecklist.x: exit 0 |\n"
                "| 2026-01-01T00:00:02Z | sc-ship | G12 | deferred: smoke | later |\n"
                "| 2026-01-01T00:00:03Z | sc-ship | manual-gate | pending | M1 |\n")
    assert "match" in c.ok("check")


def epic_of(root: Path) -> Path:
    path = root / "epic.json"
    path.write_text(json.dumps({"goal": "g", "current": "P2", "stallMinutes": 60, "carries": [], "handoffs": [],
        "plan": [{"id": "P1", "status": "merged"}, {"id": "P2", "status": "active", "reverts": "P1"},
                 {"id": "P3", "status": "dropped"}, {"id": "P4", "status": "planned"}]}), encoding="utf-8")
    return path


def test_epic_handoff(root):
    epic = epic_of(root)
    c = Cycle(root, epic={"file": str(epic), "pr": "P2"}, artifactDir="/art")
    args = ("epic-handoff", "--log", "/arch/x.log.md", "--pr", "https://h/pr/9", "--notes", "n1")
    c.ok(*args)
    e = json.loads(epic.read_text(encoding="utf-8"))
    assert [p["status"] for p in e["plan"]] == ["merged", "merged", "dropped", "planned"], e
    assert e["current"] == "P4" and e["plan"][1]["pr"] == "https://h/pr/9" and e["plan"][0]["revertedBy"] == "P2", e
    h = e["handoffs"][0]
    assert (h["from"], h["log"], h["artifactDir"], h["notes"]) == ("P2", "/arch/x.log.md", "/art", "n1"), h
    before = epic.read_bytes()
    c.refused(*args, says="already merged")
    assert epic.read_bytes() == before


def test_epic_handoff_refuses_an_open_carry(root):
    epic = epic_of(root)
    e = json.loads(epic.read_text(encoding="utf-8"))
    e["carries"] = [{"id": "K1", "target": "P2", "status": "open"}]
    epic.write_text(json.dumps(e), encoding="utf-8")
    Cycle(root, epic={"file": str(epic), "pr": "P2"}).refused("epic-handoff", "--log", "l", "--pr", "u", "--notes", "",
                                                              says="K1")


def main() -> int:
    if not shutil.which("node"):
        print("skip - node is not on PATH")
        return 1 if os.environ.get("CI") else 0
    failed = 0
    tests = {k: v for k, v in globals().items() if k.startswith("test_")}
    for name, test in tests.items():
        with tempfile.TemporaryDirectory(prefix="scdk state ") as tmp:
            try:
                test(Path(tmp))
            except Exception as e:  # noqa: BLE001 - every failure is reported with its test's name
                failed += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
    print(f"{'FAIL' if failed else 'ok'} - {len(tests) - failed}/{len(tests)} cycle-state tests")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
