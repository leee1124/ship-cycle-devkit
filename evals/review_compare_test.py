#!/usr/bin/env python3
"""Tests for review_compare.py with a fake `claude`. No network, no model. Run: python3 evals/review_compare_test.py"""

import io
import json
import random
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_compare as rc  # noqa: E402

TASK = "s-risk-revoke-invite"
FAKE = '''import json, subprocess, sys
prompt = sys.argv[sys.argv.index("-p") + 1]
role = prompt.split("Your role: ")[1].split(" reviewer")[0]
log = subprocess.run(["git", "log", "--format=%s"], capture_output=True, text=True).stdout.split("\\n")
out = {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.5, "duration_ms": 60000,
       "session_id": "s", "modelUsage": {"m": {"inputTokens": 10, "outputTokens": 5,
       "cacheCreationInputTokens": 2, "cacheReadInputTokens": 3}}}
found = [{"file": "app/teams.py", "line": 1, "severity": "High", "title": f"by {role} {len(log)}", "why": "w"}]
out["result"] = "text\\n```json\\n" + json.dumps({"findings": found}) + "\\n```\\n"
if role == "quality":
    out["result"] = "no block"
if role == "performance":
    out.update(subtype="error_max_budget_usd", is_error=True)
print(json.dumps(out))
'''


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = rc.main(list(argv))
    return code, out.getvalue() + err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)
        self.runs = self.tmp / "runs"
        self.fake = self.tmp / "fake.py"
        self.fake.write_text(FAKE, encoding="utf-8")

    def run_tool(self, *extra, tasks=TASK, max_usd="50"):
        return call("run", "--runs", str(self.runs), "--claude", str(self.fake), "--tasks", tasks,
                    "--model", "m", "--max-usd", max_usd, "--jobs", "3", *extra)

    def record(self, role, task=TASK):
        return json.loads((self.runs / f"{rc.run_name(task, role, 1)}.json").read_text(encoding="utf-8"))


class PrepareTest(Base):
    def test_two_neutral_commits_and_no_task_file(self):
        for task in rc.task_names():
            repo = rc.prepare(task, self.tmp / task)
            log = subprocess.run(["git", "-C", str(repo), "log", "--format=%s|%an", "--name-only"],
                                 capture_output=True, text=True, check=True).stdout
            self.assertNotIn("task.json", log)
            self.assertNotIn("__pycache__", log)
            self.assertEqual([line for line in log.splitlines() if "|" in line],
                             ["Update app|dev", "Initial import|dev"])
            name = subprocess.run(["git", "-C", str(repo), "config", "--local", "user.name"],
                                  capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(name, "dev")

    def test_refuses_a_directory_inside_a_checkout(self):
        (self.tmp / ".git").mkdir()
        (self.tmp / ".git" / "HEAD").write_text("ref: refs/heads/main", encoding="utf-8")
        with self.assertRaises(rc.Problem):
            rc.prepare(TASK, self.tmp / "x")


class PromptTest(Base):
    def test_roles_follow_the_skill_and_cold_gets_no_spec(self):
        skill, task = rc.SKILL.read_text(encoding="utf-8"), rc.load_task(TASK)
        prompts = {role: rc.build_prompt(role, task, skill) for role in rc.ROLES}
        for lens in rc.SPEC_LENSES:
            self.assertIn(rc.lens_bullet(skill, lens), prompts["combined"])
            self.assertIn(rc.lens_bullet(skill, lens), prompts[lens])
            self.assertIn(task["goal"], prompts[lens])
        self.assertIn("spec-blind", prompts["cold"])
        self.assertNotIn(task["goal"], prompts["cold"])
        for criterion in task["criteria"]:
            self.assertNotIn(criterion, prompts["cold"])
        for prompt in prompts.values():
            self.assertIn("## Every review checks", prompt)
            self.assertIn("## Output & severity discipline", prompt)
            self.assertNotIn(task["defects"][0]["what"], prompt)
            self.assertNotIn("seeded", prompt)


class RunTest(Base):
    def test_states_resume_and_budget(self):
        self.assertEqual(self.run_tool()[0], 0)
        ok = self.record("combined")
        self.assertEqual((ok["state"], ok["tokens"], ok["cost_usd"], ok["findings"][0]["title"]),
                         ("ok", {"in": 10, "out": 5, "cache": 5}, 0.5, "by combined 3"))
        for role in ("quality", "performance"):
            self.assertEqual(self.record(role)["state"], "undetermined")
            self.assertNotIn("findings", self.record(role))
        ledger = (self.runs / "spend.jsonl").read_text(encoding="utf-8")
        self.run_tool()
        self.assertEqual((self.runs / "spend.jsonl").read_text(encoding="utf-8"), ledger)
        self.run_tool("--retry-undetermined")
        self.assertEqual(len((self.runs / "spend.jsonl").read_text(encoding="utf-8").splitlines()), 8)

    def test_spend_stops_at_the_limit(self):
        output = self.run_tool("--run-usd", "0.5", max_usd="1.1")[1]
        self.assertIn("--max-usd reached", output)
        self.assertLessEqual(len(list(self.runs.glob("*__r1.json"))), 2)

    def test_output_that_is_not_json_is_undetermined(self):
        self.assertEqual(rc.read_outcome("boom", 1)["state"], "undetermined")
        self.assertIsNone(rc.parse_findings('```json\n{"findings": "none"}\n```'))
        self.assertEqual(rc.parse_findings('```json\n{"findings": []}\n```'), [])

    def test_the_reviewer_is_read_only(self):
        args = rc.claude_args("claude", "p", "m", 1)
        self.assertEqual(args[args.index("--tools") + 1], "Read,Grep,Glob,Bash")
        self.assertNotIn("Read", args[args.index("--allowedTools") + 1:])


class JudgeReportTest(Base):
    def test_blind_sheet_then_arms_on_the_same_units(self):
        FAKE_ALL_OK = FAKE.replace('role == "quality"', "False").replace('role == "performance"', "False")
        self.fake.write_text(FAKE_ALL_OK, encoding="utf-8")
        self.run_tool()
        self.assertEqual(call("judge", "--runs", str(self.runs))[0], 0)
        sheet = json.loads((self.runs / "sheet.json").read_text(encoding="utf-8"))
        self.assertEqual({key for f in sheet["findings"] for key in f},
                         {"id", "task", "file", "line", "severity", "title", "why"})
        self.assertEqual(len(sheet["findings"]), 6)
        self.assertEqual(call("report", "--runs", str(self.runs))[0], 2)  # no verdicts yet
        by_role = {f["title"].split()[1]: f["id"] for f in sheet["findings"]}
        verdicts = {by_role["combined"]: "false", by_role["cold"]: "cross-team", by_role["security"]: "real:x",
                    by_role["quality"]: "real:x", by_role["performance"]: "false", by_role["algorithm"]: "nope"}
        path = self.runs / "verdicts.json"
        path.write_text(json.dumps(verdicts), encoding="utf-8")
        self.assertEqual(call("report", "--runs", str(self.runs))[0], 2)  # `nope` is no seed
        verdicts[by_role["algorithm"]] = "real"
        path.write_text(json.dumps(verdicts), encoding="utf-8")
        code, text = call("report", "--runs", str(self.runs))
        self.assertEqual(code, 0)
        self.assertIn("### size S: n=1 (1 tasks), undetermined runs: 0", text)
        self.assertIn("### risk-flagged: n=1", text)
        self.assertIn("| A | 0/1 (High 0/1) | 1 (n=1) | 0 (n=1) | 10 / 5 / 5 | 0.50 | 1.0 | 1.0 |", text)
        self.assertIn("| B | 1/1 (High 1/1) | 1 (n=1) | 0 (n=1) | 20 / 10 / 10 | 1.00 | 1.0 | 2.0 |", text)
        self.assertIn("| C | 1/1 (High 1/1) | 1 (n=1) | 2 (n=1) | 50 / 25 / 25 | 2.50 | 1.0 | 5.0 |", text)

    def test_a_unit_with_an_undetermined_run_is_scored_for_no_arm(self):
        self.run_tool()
        records = rc.load_runs(self.runs)
        self.assertEqual(rc.complete_units(records), {})
        self.assertEqual(len(rc.sheet_of(records, rc.TASKS_DIR, random.Random(1))["findings"]), 4)


if __name__ == "__main__":
    unittest.main()
