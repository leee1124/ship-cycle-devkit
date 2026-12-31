#!/usr/bin/env python3
"""Tests for review_compare.py with a fake `claude`. No network, no model. Run: python3 evals/review_compare_test.py"""

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent import futures
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_compare as rc  # noqa: E402

TASK = "s-risk-remove-member"
FAKE = '''import json, os, sys
prompt = sys.stdin.buffer.read().decode("utf-8")
role = prompt.split("Your role: ")[1].split(" reviewer")[0]
ledger = os.environ.get("FAKE_LEDGER")
if ledger:
    with open(ledger + "." + role, "w") as seen:
        seen.write(open(ledger).read())
out = {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.5, "duration_ms": 60000,
       "session_id": "s", "modelUsage": {"m": {"inputTokens": 10, "outputTokens": 5,
       "cacheCreationInputTokens": 2, "cacheReadInputTokens": 3}}}
found = [{"file": "app/teams.py", "line": 1, "severity": "High", "title": f"by {role}", "why": "w"}]
if role == os.environ.get("FAKE_DENIED"):
    found, out["permission_denials"] = [], [{"tool_name": "Read"}]
out["result"] = "text\\n```json\\n" + json.dumps({"findings": found}) + "\\n```\\n"
if role == "quality":
    out["result"] = "no block"
if role == "performance":
    out.update(subtype="error_max_budget_usd", is_error=True)
print(json.dumps(out))
'''
ALL_OK = FAKE.replace('role == "quality"', "False").replace('role == "performance"', "False")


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
            self.assertNotIn("proof.py", log)
            self.assertNotIn("__pycache__", log)
            self.assertEqual([line for line in log.splitlines() if "|" in line],
                             ["Update app|dev", "Initial import|dev"])
            name = subprocess.run(["git", "-C", str(repo), "config", "--local", "user.name"],
                                  capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(name, "dev")

    def test_an_inherited_git_dir_is_ignored(self):
        victim = self.tmp / "victim"
        victim.mkdir()
        subprocess.run(["git", "-C", str(victim), "init", "-q"], check=True)
        before = sorted(str(p) for p in victim.rglob("*"))
        hostile = {"GIT_DIR": str(victim / ".git"), "GIT_WORK_TREE": str(victim), "GIT_INDEX_FILE": str(victim / "i")}
        with mock.patch.dict(os.environ, hostile):
            repo = rc.prepare(TASK, self.tmp / "safe")
            self.assertEqual([k for k in rc.child_env() if k.startswith("GIT_")], [])
        self.assertTrue((repo / ".git" / "HEAD").is_file())
        self.assertEqual(sorted(str(p) for p in victim.rglob("*")), before)

    def test_refuses_a_directory_inside_a_checkout(self):
        (self.tmp / ".git").mkdir()
        (self.tmp / ".git" / "HEAD").write_text("ref: refs/heads/main", encoding="utf-8")
        with self.assertRaises(rc.Problem):
            rc.prepare(TASK, self.tmp / "x")


class TasksTest(Base):
    def test_every_seed_is_reproduced(self):
        """Each task's own tests pass, and its proof.py shows every seeded defect at work (`test_seed_<id>`)."""
        for task in rc.task_names():
            with self.subTest(task=task):
                proof = (rc.TASKS_DIR / task / "proof.py").read_text(encoding="utf-8")
                self.assertEqual(sorted(re.findall(r"def test_seed_(\w+)", proof)),
                                 sorted(d["id"].replace("-", "_") for d in rc.load_task(task)["defects"]))
                tree = self.tmp / task
                for source in ("base", f"{task}/change"):
                    shutil.copytree(rc.TASKS_DIR / source, tree, dirs_exist_ok=True)
                (tree / "tests" / "test_proof.py").write_text(proof, encoding="utf-8")
                done = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                                      cwd=tree, capture_output=True, text=True, encoding="utf-8", errors="replace")
                self.assertEqual(done.returncode, 0, done.stderr)


class PromptTest(Base):
    def test_roles_follow_the_skill_and_cold_gets_no_spec(self):
        skill, task = rc.SKILL.read_text(encoding="utf-8"), rc.load_task(TASK)
        diff = rc.task_diff(TASK)
        self.assertIn("+def remove_member", diff)
        prompts = {role: rc.build_prompt(role, task, skill, diff) for role in rc.ROLES}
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
            self.assertIn(diff, prompt)
            self.assertNotIn("git diff HEAD", prompt)


class RunTest(Base):
    def test_states_resume_and_budget(self):
        self.assertEqual(self.run_tool()[0], 0)
        ok = self.record("combined")
        self.assertEqual((ok["state"], ok["model"], ok["tokens"], ok["cost_usd"], ok["findings"][0]["title"]),
                         ("ok", "m", {"in": 10, "out": 5, "cache": 5}, 0.5, "by combined"))
        self.assertTrue(ok["prompt_hash"] and ok["task_hash"])
        for role in ("quality", "performance"):
            self.assertEqual(self.record(role)["state"], "undetermined")
            self.assertNotIn("findings", self.record(role))
        ledger = (self.runs / "spend.jsonl").read_text(encoding="utf-8")
        self.run_tool()
        self.assertEqual((self.runs / "spend.jsonl").read_text(encoding="utf-8"), ledger)
        self.run_tool("--retry-undetermined")
        self.assertEqual(rc.Budget(self.runs / "spend.jsonl", 9, 1).spent(), 4.0)

    def test_the_cost_is_reserved_in_the_ledger_before_the_launch(self):
        with mock.patch.dict(os.environ, {"FAKE_LEDGER": str(self.runs / "spend.jsonl")}):
            self.run_tool("--roles", "cold", "--run-usd", "0.75")
        seen = json.loads((self.runs / "spend.jsonl.cold").read_text(encoding="utf-8"))
        self.assertEqual((seen["usd"], seen["state"]), (0.75, "reserved"))
        lost = self.tmp / "lost.jsonl"
        rc.Budget(lost, 9, 2).reserve("x")
        self.assertEqual(rc.Budget(lost, 9, 2).spent(), 2)  # never settled: the whole cap stays spent

    def test_a_second_process_is_refused_and_the_lock_is_released(self):
        self.runs.mkdir()
        (self.runs / "lock").write_text("123", encoding="utf-8")
        code, output = self.run_tool()
        self.assertEqual(code, 2)
        self.assertIn("lock", output)
        self.assertTrue((self.runs / "lock").is_file())
        (self.runs / "lock").unlink()
        self.run_tool()
        self.assertFalse((self.runs / "lock").exists())

    def test_the_budget_waits_for_running_calls(self):
        budget = rc.Budget(self.tmp / "l.jsonl", 1.0, 0.6)
        first, got = budget.reserve("a"), []
        waiter = threading.Thread(target=lambda: got.append(budget.reserve("b")), daemon=True)
        waiter.start()
        waiter.join(0.3)
        self.assertTrue(waiter.is_alive())
        budget.settle(first, "a", 0.1)
        waiter.join(5)
        self.assertEqual(got[0].cap, 0.6)

    def test_no_call_starts_after_an_interrupt(self):
        started, released, calls = threading.Event(), threading.Event(), []

        def slow(*args):
            calls.append(1)
            started.set()
            released.wait(1)
            return {"state": "undetermined", "cost_usd": 0.1}

        def interrupted(future, timeout=None):
            started.wait(5)
            raise KeyboardInterrupt

        with mock.patch.object(rc, "execute", slow), mock.patch.object(futures.Future, "result", interrupted):
            with self.assertRaises(KeyboardInterrupt):
                self.run_tool("--run-usd", "1", max_usd="1.6")  # one call runs, two threads wait in reserve
        self.assertEqual(len(calls), 1)

    def test_a_half_written_ledger_line_is_named(self):
        self.runs.mkdir()
        (self.runs / "spend.jsonl").write_text('{"id": "a", "usd": 1}\n{"id": "b", "us', encoding="utf-8")
        code, output = self.run_tool()
        self.assertEqual(code, 2, output)
        self.assertIn("spend.jsonl line 2", output)

    def test_a_failed_settle_still_frees_the_slot_and_stops(self):
        budget = rc.Budget(self.tmp / "l.jsonl", 9, 1)
        held = budget.reserve("a")
        with mock.patch.object(budget, "_write", side_effect=OSError("full")), self.assertRaises(OSError):
            budget.settle(held, "a", 0.1)
        self.assertEqual(budget.running, 0)
        self.assertIsNone(budget.reserve("b"))

    def test_one_skill_version_and_one_task_version_across_roles(self):
        tasks, skill = self.tmp / "tasks", self.tmp / "SKILL.md"
        shutil.copytree(rc.TASKS_DIR, tasks)
        def role(name):
            return call("--tasks-dir", str(tasks), "run", "--runs", str(self.runs), "--claude", str(self.fake),
                        "--tasks", TASK, "--roles", name, "--model", "m", "--max-usd", "50")
        self.assertEqual(role("cold")[0], 0)
        text = rc.SKILL.read_text(encoding="utf-8")
        skill.write_text(text.replace("- **security**:", "- **security**: (edited)"), encoding="utf-8")
        with mock.patch.object(rc, "SKILL", skill):
            self.assertEqual(role("algorithm")[0], 2)
        (tasks / TASK / "change" / "app" / "extra.py").write_text("x = 1\n", encoding="utf-8")
        self.assertEqual(role("algorithm")[0], 2)
        stored = self.record("cold")
        for field in ("kit_hash", "task_hash"):
            with self.assertRaises(rc.Problem):
                rc.one_version([stored, dict(stored, role="security", prompt_hash="p", **{field: "other"})])
        self.assertEqual(rc.one_version([stored, dict(stored, role="security", prompt_hash="p")]), "m")

    def test_a_paid_result_is_stored_even_when_the_ledger_fails(self):
        write = rc.Budget._write

        def full_disk(budget, key, name, usd, state):
            if state == "settled":
                raise OSError("full")
            write(budget, key, name, usd, state)

        with mock.patch.object(rc.Budget, "_write", full_disk), self.assertRaises(OSError):
            self.run_tool("--roles", "cold")
        self.assertEqual(self.record("cold")["state"], "ok")

    def test_another_prompt_for_the_same_role_is_refused_before_paying(self):
        self.run_tool("--roles", "cold")
        path = self.runs / f"{rc.run_name(TASK, 'cold', 1)}.json"
        path.write_text(json.dumps(dict(self.record("cold"), prompt_hash="other")), encoding="utf-8")
        ledger = (self.runs / "spend.jsonl").read_text(encoding="utf-8")
        self.assertEqual(self.run_tool("--roles", "cold", "--repeat", "2")[0], 2)
        self.assertEqual((self.runs / "spend.jsonl").read_text(encoding="utf-8"), ledger)

    def test_report_refuses_records_without_a_kit_hash(self):
        record = {"task": TASK, "role": "cold", "repeat": 1, "model": "m", "state": "ok"}
        with self.assertRaisesRegex(rc.Problem, "kit_hash"):
            rc.one_version([record])

    def test_a_stopped_run_does_not_blame_the_budget(self):
        budget = rc.Budget(self.tmp / "l.jsonl", 9, 1)
        budget.stop()
        line, started = rc.run_one((TASK, "cold", 1), None, budget, {})
        self.assertFalse(started)
        self.assertIn("stopped", line)
        self.assertNotIn("max-usd", line)

    def test_spend_stops_at_the_limit_with_a_failing_exit(self):
        code, output = self.run_tool("--run-usd", "0.5", max_usd="1.1")
        self.assertEqual(code, 3)
        self.assertIn("--max-usd reached", output)
        self.assertEqual(len(list(self.runs.glob("*__r1.json"))), 2)

    def test_runs_of_another_model_prompt_or_task_are_not_mixed_in(self):
        tasks = self.tmp / "tasks"
        shutil.copytree(rc.TASKS_DIR, tasks)
        def again(model="m"):
            return call("--tasks-dir", str(tasks), "run", "--runs", str(self.runs), "--claude", str(self.fake),
                        "--tasks", TASK, "--model", model, "--max-usd", "50")
        self.assertEqual(again()[0], 0)
        code, output = again("other")
        self.assertEqual(code, 2)
        self.assertIn("new --runs directory", output)
        (tasks / TASK / "change" / "app" / "extra.py").write_text("x = 1\n", encoding="utf-8")
        code, output = again()
        self.assertEqual(code, 2)
        self.assertIn("new --runs directory", output)

    def test_parser_takes_backticks_and_rejects_a_bad_block(self):
        self.assertEqual(rc.read_outcome("boom", 1)["state"], "undetermined")
        self.assertIsNone(rc.parse_findings('```json\n{"findings": "none"}\n```'))
        self.assertEqual(rc.parse_findings('```json\n{"findings": []}\n```'), [])
        inside = [{"title": "t", "why": "use ``` or ```json here"}]
        self.assertEqual(rc.parse_findings("```json\n" + json.dumps({"findings": inside}) + "\n```"), inside)

    def test_null_numbers_and_denied_empty_answers(self):
        out = {"subtype": "success", "result": '```json\n{"findings": []}\n```', "duration_ms": None,
               "total_cost_usd": None, "modelUsage": {"m": {"inputTokens": None}}}
        got = rc.read_outcome(json.dumps(out), 0)
        self.assertEqual((got["state"], got["duration_s"], got["tokens"]["in"]), ("ok", 0, 0))
        out["permission_denials"] = [{}]
        self.assertEqual(rc.read_outcome(json.dumps(out), 0)["state"], "undetermined")

    def test_the_reviewer_gets_no_shell_and_no_write_tool(self):
        args = rc.claude_args("claude", "m", 1)
        self.assertEqual(args[args.index("--tools") + 1], "Read,Grep,Glob")
        self.assertIn("--restricted", args)
        self.assertNotIn("--allowedTools", args)
        self.assertFalse([a for a in args if "Bash" in a])


class JudgeReportTest(Base):
    def judged(self, fake=ALL_OK):
        self.fake.write_text(fake, encoding="utf-8")
        self.run_tool()
        self.assertEqual(call("judge", "--runs", str(self.runs))[0], 0)
        sheet = json.loads((self.runs / "judge" / "sheet.json").read_text(encoding="utf-8"))
        return sheet, {f["title"].split()[1]: f["id"] for f in sheet["findings"]}

    def report(self, verdicts):
        (self.runs / "judge" / "verdicts.json").write_text(json.dumps(verdicts), encoding="utf-8")
        return call("report", "--runs", str(self.runs))

    def test_blind_sheet_then_arms_on_the_same_units(self):
        sheet, by_role = self.judged()
        self.assertEqual({key for f in sheet["findings"] for key in f},
                         {"id", "task", "file", "line", "severity", "title", "why"})
        self.assertEqual(len(sheet["findings"]), 6)
        self.assertEqual(sorted(p.name for p in (self.runs / "judge").iterdir()), ["sheet.json"])
        self.assertTrue((self.runs / "salt").is_file())
        self.assertEqual(call("report", "--runs", str(self.runs))[0], 2)  # no verdicts yet
        verdicts = {by_role["combined"]: "false", by_role["cold"]: ["invite-lets-back-in"], by_role["security"]: "real:x",
                    by_role["quality"]: "real:x", by_role["performance"]: "false:y", by_role["algorithm"]: "false:y"}
        for bad in ("nope", 3, None, [], ["real"], [1], {"a": 1}):
            code, output = self.report(dict(verdicts, **{by_role["algorithm"]: bad}))
            self.assertEqual(code, 2, bad)
            self.assertIn(by_role["algorithm"], output)
        self.assertEqual(self.report([1])[0], 2)
        code, text = self.report(verdicts)
        self.assertEqual(code, 0, text)
        self.assertIn("Model: m.", text)
        self.assertIn("### size S: n=1 (1 tasks)", text)
        self.assertIn("### risk-flagged: n=1", text)
        self.assertIn("| A | 0/1 (High 0/1) | 1/1 (n=1) | 0/0 (n=1) | 10 / 5 / 5 | 0.50 | 1.0 | 1.0 |", text)
        self.assertIn("| B | 1/1 (High 1/1) | 1/1 (n=1) | 0/0 (n=1) | 20 / 10 / 10 | 1.00 | 1.0 | 2.0 |", text)
        self.assertIn("| C | 1/1 (High 1/1) | 1/2 (n=1) | 1/2 (n=1) | 50 / 25 / 25 | 2.50 | 1.0 | 5.0 |", text)

    def test_ids_follow_the_content_and_the_salt(self):
        record = {"task": TASK, "role": "cold", "repeat": 1, "findings": [{"title": "a"}]}
        other = dict(record, findings=[{"title": "b"}])
        self.assertNotEqual(rc.finding_id(record, 0, "s"), rc.finding_id(other, 0, "s"))
        self.assertNotEqual(rc.finding_id(record, 0, "s"), rc.finding_id(record, 0, "t"))

    def test_a_unit_with_an_undetermined_run_is_scored_for_no_arm(self):
        timeout = FAKE.replace('if role == "performance":', 'if role == "performance":\n    out["total_cost_usd"] = None')
        sheet, _ = self.judged(timeout)
        records = rc.load_runs(self.runs)
        self.assertEqual(rc.complete_units(records), {})
        self.assertEqual(len(sheet["findings"]), 4)
        code, text = self.report({})
        self.assertEqual(code, 0, text)
        self.assertIn("undetermined runs: 2 (USD 0.50 known, 1 of unknown cost)", text)

    def test_an_answer_without_a_cost_is_not_free(self):
        no_cost = ALL_OK.replace("print(json.dumps(out))", 'if role == "cold":\n    out["total_cost_usd"] = None\nprint(json.dumps(out))')
        sheet, _ = self.judged(no_cost)
        code, text = self.report({f["id"]: "false" for f in sheet["findings"]})
        self.assertEqual(code, 0, text)
        self.assertIn("| 0.50 (+1 unknown) |", text)
        self.assertIn("answered runs of unknown cost: 1", text)

    def test_denials_are_counted(self):
        with mock.patch.dict(os.environ, {"FAKE_DENIED": "cold"}):
            self.judged()
        self.assertEqual(self.record("cold")["state"], "undetermined")
        self.assertIn("permission denials: 1 in 1 runs", self.report({})[1])


if __name__ == "__main__":
    unittest.main()
