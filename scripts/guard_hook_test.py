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


def test_a_directory_it_cannot_read_is_let_through(tmp):
    r = Repo(tmp, branch="main")
    wt = r.worktree("feat/y")
    for command in (f"WT='{wt}'; cd \"$WT\" && git commit -m x", 'git -C "$WT" commit -m x', "cd ~/zzz && git commit -m x",
                    "cd `pwd`/x && git commit -m x", "cd $(git rev-parse --show-cdup) && git commit -m x",
                    "git worktree add new/b -b feat/b && cd new/b && git commit -m x", f"pushd '{wt}' && git commit -m x",
                    "cd - && git commit -m x", "cd && git commit -m x"):
        assert bash(r.top, command) is None, command
    assert bash(r.top, f"cd \"$WT\"; cd '{r.top}' && git commit -m x"), "an absolute path is readable again"


def test_the_branch_is_followed_through_a_command(tmp):
    r = Repo(tmp, branch="main")
    wt = r.worktree("feat/y")
    (r.top / "f").write_text("", encoding="utf-8")
    refs = r.top / ".git" / "refs" / "heads"
    refs.mkdir(parents=True)
    for name in ("main", "topic"):
        (refs / name).write_text("0" * 40, encoding="utf-8")
    (r.top / ".git" / "packed-refs").write_text(f"{'0' * 40} refs/heads/packed\n", encoding="utf-8")
    for command in ("git checkout -- f && git commit -m x", "git checkout f && git commit -m x", "git checkout HEAD -- f; git commit -m x",
                    "git checkout main && git commit -m x", f"(cd '{wt}' && ls); git commit -m x",
                    f"x=$(cd '{wt}' && ls); git commit -m x", "git switch -c a && git switch main && git commit -m x",
                    "if git commit -m x; then ls; fi", "env A=1 git commit -m x", "timeout 60 git commit -m x",
                    "timeout -k 5 60 git commit -m x", "command git commit -m x"):
        assert bash(r.top, command), command
    for command in ("git checkout topic && git commit -m x", "git checkout packed && git commit -m x", "git switch topic; git commit -m x",
                    "git checkout -b n && git commit -m x", "git checkout -B n && git commit -m x", "git switch --create n && git commit -m x",
                    "git switch - && git commit -m x", "git checkout --detach && git commit -m x", "git checkout remote-one && git commit -m x"):
        assert bash(r.top, command) is None, command
    assert bash(wt, "git switch main && git commit -m x")


def test_message_text_is_not_a_command(tmp):
    r = Repo(tmp)
    wt = r.worktree("feat/y", stage="sc-implement")
    message = "git commit -m \"$(cat <<'EOF'\nfix 5\" (now\ngit stash\nEOF\n)\""
    assert bash(wt, message) is None
    assert "stash" in (bash(wt, message + " && git stash") or "")
    assert bash(wt, "cat <<-EOF\n\tx\n\tEOF\ngit stash"), "a <<- body ends at a tab-indented delimiter"


def test_harmless_forms_are_let_through(tmp):
    r = Repo(tmp, branch="main", frozen=True)
    for command in ("git commit --dry-run", "git commit --help", "git stash --help"):
        assert bash(r.top, command) is None, command
    assert bash(r.top, "git commit -n -m x"), "-n is --no-verify on a commit"
    Repo.head(r.top / ".git", "feat/x")
    for command in ("git clean -n", "git clean -nfd", "git switch -h", "git push --dry-run", "git worktree prune --dry-run"):
        assert bash(r.top, command) is None, command


def protected_repo(tmp):
    r = Repo(tmp, branch="main")
    r.worktree("feat/y")
    refs = r.top / ".git" / "refs" / "heads"
    (refs / "feat").mkdir(parents=True)
    for name in ("main", "topic", "feat/x"):
        (refs / name).write_text("0" * 40, encoding="utf-8")
    return r


def check(cwd, denied=(), allowed=()):
    wrong = [("allowed", c) for c in denied if not bash(cwd, c)] + [("denied", c) for c in allowed if bash(cwd, c)]
    assert not wrong, wrong


def test_redirections_are_not_arguments(tmp):
    r = protected_repo(tmp)
    check(r.top, allowed=[f"git checkout topic {redirect} && git commit -m x" for redirect in (
        "2>/dev/null", "2>&1", ">/dev/null", "> /dev/null 2>&1", ">>log", ">| log", "< /dev/null", "&>/dev/null", "&>> log", "<&0",
        ">&2", "2> 'a b'")])
    check(r.top, allowed=("git switch 2>&1 topic && git commit -m x", "git >log checkout topic && git commit -m x"),
          denied=("git commit -am x > /dev/null 2>&1", "git 2>&1 commit -m x", "diff <(ls) >(cat); git commit -m x",
                  "cat <<EOF > f\ngit stash\nEOF\ngit commit -m x"))
    Repo.head(r.top / ".git", "feat/x")
    check(r.top, denied=[f"git {verb} main {redirect} && git commit -m x" for verb in ("checkout", "switch")
                         for redirect in ("2>/dev/null", "2>&1", ">/dev/null 2>&1")])


def test_here_strings_and_shifts_are_not_here_documents(tmp):
    r = protected_repo(tmp)
    check(r.top, denied=('cat <<< "x"\ngit commit -m x', "cat <<<x\ngit commit -m x", "x=$((1<<2))\ngit commit -m x",
                         "((x = 1 << n))\ngit commit -m x", 'echo "$((1<<a))"\ngit commit -m x'),
          allowed=("cat <<EOF\ngit commit -m x\nEOF", "x=$((1<<2)); cat <<EOF\ngit commit -m x\nEOF"))


def test_more_ways_to_move_the_branch(tmp):
    r = protected_repo(tmp)
    check(r.top, allowed=[f"{move} && git commit -m x" for move in (
        "git checkout -bfoo", "git checkout -qb foo", "git switch -qc foo", "git switch -cfoo", "git checkout --orphan=foo",
        "git switch --create=foo", "git switch --orphan foo", "git switch -C foo", "git checkout feat/x --", "git branch -m new",
        "git branch -M new", "git branch --move main new")])
    check(r.top, denied=("git branch -m topic new && git commit -m x", "git checkout topic -- && git checkout main -- && git commit -m x"))
    Repo.head(r.top / ".git", "feat/x")
    check(r.top, denied=("git switch -C main && git commit -m x", "git switch --orphan main && git commit -m x",
                         "git branch -m main && git commit -m x", "git checkout main -- && git commit -m x"))


def test_another_git_dir_is_unknown(tmp):
    r = protected_repo(tmp)
    other = r.top / ".git" / "worktrees" / "wt"
    check(r.top, allowed=(f"git --git-dir='{other}' commit -m x", "git --git-dir ../o/.git commit -m x",
                          f"GIT_DIR='{other}' git commit -m x", f"env GIT_DIR='{other}' git commit -m x"),
          denied=("git --git-dir x status && git commit -m x",))


def test_dry_runs_and_read_only_apply(tmp):
    r = Repo(tmp, frozen=True)
    check(r.top, allowed=("git push -n", "git rm -n f", "git mv -n a b", "git worktree prune -n", "git apply --check p",
                          "git apply --stat p", "git apply --numstat p", "git apply --summary p"),
          denied=("git apply --check --apply p", "git apply --stat --apply p", "git commit -n -m x", "git worktree add -n p"))


def test_a_snapshot_freeze_allows_its_detached_worktree(tmp):
    r = Repo(tmp, frozen=True)
    add = "git worktree add --detach ../snap abc123"
    assert bash(r.top, add), "no releaseOn: denied"
    state = r.top / ".claude" / "ship-cycle" / "feat-x.json"
    data = json.loads(state.read_text(encoding="utf-8"))
    data["gitFreeze"]["releaseOn"] = "snapshot"
    state.write_text(json.dumps(data), encoding="utf-8")
    check(r.top, allowed=(add, "git worktree add -d ../snap HEAD"),
          denied=("git worktree add ../snap", "git worktree add -b n ../snap", "git worktree remove ../snap", "git checkout -b y"))
    Repo.state(r.top, "feat/other", "sc-review", frozen=True)
    check(r.top, denied=(add,))


def test_toplevel_of_the_current_checkout(tmp):
    r = protected_repo(tmp)
    check(r.top, denied=('cd "$(git rev-parse --show-toplevel)" && git commit -m x', "cd $(git rev-parse --show-toplevel); git commit -m x"),
          allowed=('cd "$(git rev-parse --show-toplevel)/.." && git commit -m x', "cd $(git rev-parse --show-toplevel)/x && git commit -m x"))


def test_prefixes_keywords_and_popd(tmp):
    r = protected_repo(tmp)
    check(r.top, denied=[f"{prefix} git commit -m x" for prefix in (
        "exec", "exec -a n", "nohup", "nice", "nice -n 5", "env -u A", "env -i A=1", "if false; then :; elif", "while", "until")],
          allowed=("popd && git commit -m x", "popd; git commit -m x"))


def test_default_protected_branches(tmp):
    r = Repo(tmp)
    for branch in ("main", "master", "dev"):
        Repo.head(r.top / ".git", branch)
        assert bash(r.top, "git commit -m x"), branch


def test_terminal_and_parked_cycles(tmp):
    r = Repo(tmp)
    for stage, spawn in (("complete", False), ("failed", False), ("cancelled", False), ("parked", False), ("sc-qa", True)):
        Repo.state(r.top, "feat/x", stage, frozen=True)
        assert bool(hook(r.top, "Agent", {"prompt": "p"})) == spawn, stage
        assert bool(bash(r.top, "git reset --hard")) == (stage in ("parked", "sc-qa")), stage


def test_network_paths_are_not_followed(tmp):
    r = Repo(tmp, branch="main")
    (r.top / ".git" / "commondir").write_text("//server/share/.git\n", encoding="utf-8")
    assert bash(r.top, "git commit -m x") is None
    assert hook(Path("//server/share"), "Bash", {"command": "git commit -m x"}) is None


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
    for verb in ("commit", "merge", "rebase", "reset", "checkout", "switch", "cherry-pick", "revert", "pull", "am", "stash",
                 "restore", "clean", "push", "apply", "rm", "mv", "update-ref", "branch -f y HEAD~1", "branch --force y",
                 "branch -m y", "branch -M y", "worktree move a b", "worktree prune"):
        assert "gitFreeze" in (bash(r.top, f"git {verb}") or ""), verb
    for command in ("git status", "git diff", "git worktree list", "git fetch", "git add -A", "git branch --list",
                    "base=$(git stash create)"):
        assert bash(r.top, command) is None, command


def test_a_freeze_elsewhere_binds_worktree_commands_only(tmp):
    r = Repo(tmp)
    wt = r.worktree("feat/y", stage="sc-review", frozen=True)
    for command in (f"git worktree remove --force '{wt}'", "git worktree prune", "git worktree add ../n"):
        assert "gitFreeze" in (bash(r.top, command) or ""), command
    assert bash(r.top, "git commit -m x") is None


def test_stash_in_a_linked_worktree(tmp):
    r = Repo(tmp)
    wt = r.worktree("feat/y", stage="sc-implement")
    for command in ("git stash", "git stash push -u", "git stash pop"):
        assert "stash" in (bash(wt, command) or ""), command
    for command in ("git stash list", "git stash show -p", "base=$(git stash create)"):
        assert bash(wt, command) is None, command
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
