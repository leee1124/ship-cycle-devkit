#!/usr/bin/env python3
"""Behaviour test for hooks/guard.cjs (#203): opt-in, active only during a cycle, four mechanical rules, fail-open.
Repos are built by hand (no `git` binary needed). Stdlib only; needs `node`."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HOOK = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "hooks" / "guard.cjs"


class Repo:
    def __init__(self, root: Path, branch: str = "feat/x", stage: str = "sc-implement", frozen: bool = False,
                 overlay: object = None) -> None:
        self.top = root / "main repo"
        (self.top / ".git").mkdir(parents=True)
        self.head(self.top / ".git", branch)
        self.state(self.top, "feat/x", stage, frozen)
        if overlay is not None:
            (self.top / ".claude" / "ship-cycle.config.json").write_text(json.dumps(overlay), encoding="utf-8")

    @staticmethod
    def head(git_dir: Path, branch: str) -> None:
        (git_dir / "HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")

    @staticmethod
    def state(top: Path, branch: str, stage: str, frozen: bool = False) -> None:
        d = top / ".claude" / "ship-cycle"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{branch.replace('/', '-')}.json").write_text(json.dumps(
            {"branch": branch, "stage": stage, "gitFreeze": {"active": frozen, "branch": branch}}), encoding="utf-8")

    def worktree(self, branch: str, stage: str | None = None, frozen: bool = False) -> Path:
        top = self.top.parent / "linked wt"
        git_dir = self.top / ".git" / "worktrees" / "wt"
        git_dir.mkdir(parents=True)
        top.mkdir()
        self.head(git_dir, branch)
        (git_dir / "gitdir").write_text(f"{top / '.git'}\n", encoding="utf-8")
        (git_dir / "commondir").write_text("../..\n", encoding="utf-8")
        (top / ".git").write_text(f"gitdir: {git_dir}\n", encoding="utf-8")
        if stage:
            self.state(top, branch, stage, frozen)
        return top


def hook(cwd: Path, tool: str, tool_input: dict, flag: str | None = "on", raw: bytes | None = None) -> str | None:
    """The denial reason, or None when the call is let through."""
    env = {k: v for k, v in os.environ.items() if k != "SHIP_CYCLE_GUARD"}
    if flag is not None:
        env["SHIP_CYCLE_GUARD"] = flag
    data = raw if raw is not None else json.dumps(
        {"hook_event_name": "PreToolUse", "cwd": str(cwd), "tool_name": tool, "tool_input": tool_input}).encode()
    p = subprocess.run(["node", str(HOOK)], input=data, capture_output=True, env=env, timeout=10)
    assert p.returncode == 0, (p.returncode, p.stderr)
    if not p.stdout:
        return None
    out = json.loads(p.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse" and out["permissionDecision"] == "deny", out
    return out["permissionDecisionReason"]


def bash(cwd: Path, command: str, **kw: object) -> str | None:
    return hook(cwd, "Bash", {"command": command}, **kw)


def test_commit_on_a_protected_branch(tmp):
    r = Repo(tmp, branch="main")
    for command in ("git commit -m x", "git add -A && git commit -m 'a; b'", "GIT_AUTHOR_NAME=x git -c a.b=c commit",
                    f"cd / && git -C '{r.top}' commit -m x", "(git commit -m x)", "echo a\ngit commit -m x"):
        reason = bash(r.top, command)
        assert reason and "protected branch `main`" in reason and "feature branch" in reason, (command, reason)


def test_commit_let_through(tmp):
    r = Repo(tmp, branch="main")
    wt = r.worktree("feat/y")
    for command in ("git status", "echo 'git commit -m x'", "git log --grep commit", "git switch -c feat/z && git commit -m x",
                    f"cd '{wt}' && git commit -m x", f"git -C '{wt}' commit -m x",
                    "cat > f <<'EOF'\ngit commit -m x\nEOF\n", "# git commit"):
        assert bash(r.top, command) is None, command


def test_protected_branches_come_from_the_overlay(tmp):
    r = Repo(tmp, branch="trunk", overlay={"vcs": {"protectedBranches": ["trunk"], "maintainedBranches": ["rel/1"]}})
    assert bash(r.top, "git commit -m x")
    Repo.head(r.top / ".git", "rel/1")
    assert bash(r.top, "git commit -m x")
    Repo.head(r.top / ".git", "main")
    assert bash(r.top, "git commit -m x") is None


def test_a_cycle_in_another_worktree_counts(tmp):
    r = Repo(tmp, branch="main", stage="complete")
    assert bash(r.top, "git commit -m x") is None, "no active cycle: silent"
    r.worktree("feat/y", stage="sc-review")
    assert bash(r.top, "git commit -m x")


def test_model_is_required_on_a_spawn(tmp):
    r = Repo(tmp)
    for tool in ("Task", "Agent"):
        assert "`model`" in hook(r.top, tool, {"prompt": "p", "subagent_type": "general-purpose"})
        assert hook(r.top, tool, {"prompt": "p", "model": "opus"}) is None
        assert hook(r.top, tool, {"prompt": "p", "subagent_type": "fork"}) is None
    Repo.head(r.top / ".git", "other")
    assert hook(r.top, "Agent", {"prompt": "p"}) is None, "no cycle on this branch"


def test_git_freeze(tmp):
    r = Repo(tmp, frozen=True)
    for command in ("git commit -m x", "git rebase main", "git checkout -b y", "git worktree remove ../a", "git reset --hard"):
        assert "gitFreeze" in (bash(r.top, command) or ""), command
    for command in ("git status", "git diff", "git worktree list", "git fetch", "git add -A"):
        assert bash(r.top, command) is None, command


def test_stash_in_a_linked_worktree(tmp):
    r = Repo(tmp)
    wt = r.worktree("feat/y", stage="sc-implement")
    for command in ("git stash", "git stash push -u", "git stash pop"):
        assert "stash" in (bash(wt, command) or ""), command
    assert bash(wt, "git stash list") is None
    assert bash(r.top, "git stash") is None


def test_opt_in_and_fail_open(tmp):
    r = Repo(tmp, branch="main")
    for flag in (None, "", "off", "0"):
        assert bash(r.top, "git commit -m x", flag=flag) is None, flag
    for raw in (b"", b"{", b"[]", b'{"tool_name": 3}', b'{"tool_name":"Bash","tool_input":null,"cwd":"/no/such"}'):
        assert hook(r.top, "", {}, raw=raw) is None, raw
    (r.top / ".claude" / "ship-cycle" / "feat-x.json").write_text("{broken", encoding="utf-8")
    assert bash(r.top, "git commit -m x") is None


def test_large_command(tmp):
    r = Repo(tmp, branch="main")
    assert bash(r.top, "cat > f <<'EOF'\n" + "x" * 300_000 + "\nEOF\ngit commit -m x")


def main() -> int:
    if not shutil.which("node"):
        print("skip - node is not on PATH")
        return 1 if os.environ.get("CI") else 0
    failed = 0
    tests = {k: v for k, v in globals().items() if k.startswith("test_")}
    for name, test in tests.items():
        with tempfile.TemporaryDirectory(prefix="scdk guard ") as tmp:
            try:
                test(Path(tmp).resolve())
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
    print(f"{'FAIL' if failed else 'ok'} - {len(tests) - failed}/{len(tests)} guard hook tests")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
