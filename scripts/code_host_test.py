#!/usr/bin/env python3
"""Behaviour test for scripts/code-host.cjs (#202) against a local fake of the GitHub REST API. Never uses the network
or a real credential: a stub `git` on PATH hands out a fake token. Stdlib only; needs `node` and a POSIX shell."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "code-host.cjs"
TOKEN = "fake-token-for-test"
SHA = "a" * 40


class Fake(BaseHTTPRequestHandler):
    calls: list = []
    routes: dict = {}

    def _serve(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        Fake.calls.append((self.command, self.path, json.loads(body) if body else None, self.headers.get("Authorization")))
        status, data = Fake.routes.get((self.command, self.path), (404, {"message": "Not Found"}))
        if isinstance(data, list) and data and data[0] == "seq":
            data = data.pop(1) if len(data) > 2 else data[1]
        if status == 0:  # drop the connection after the request arrived
            self.close_connection = True
            return
        out = b'{"number": 3, "ht' if data == "cut" else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    do_GET = do_POST = do_PUT = do_PATCH = _serve

    def log_message(self, *_: object) -> None:
        pass


def call(tmp: Path, port: int, *args: str, adapter: str = "rest", stdin: str = "",
         agreed: list | None = None) -> subprocess.CompletedProcess:
    state = tmp / "state.json"
    state.write_text(json.dumps({"env": {"host": {"adapter": adapter, "repos": agreed or []}}}), encoding="utf-8")
    stub = tmp / "bin"
    stub.mkdir(exist_ok=True)
    git = stub / "git"
    git.write_text("#!/bin/sh\n[ \"$1\" = remote ] && { printf 'origin\\thttps://u@github.com/O/r.git (fetch)\\n"
                   "up\\tgit@github.com:up/stream.git (fetch)\\nalt\\tssh://git@ssh.github.com:443/k/l.git (fetch)\\nghe\\thttps://ghe.example/x/y.git (fetch)\\n'; exit; }\n"
                   f"cat >/dev/null\necho username=u\necho password={TOKEN}\n", encoding="utf-8")
    git.chmod(0o755)
    env = {**os.environ, "PATH": f"{stub}{os.pathsep}{os.environ['PATH']}",
           "SHIP_CYCLE_TEST_API": f"http://127.0.0.1:{port}", "SHIP_CYCLE_POLL_MS": "10"}
    p = subprocess.run(["node", str(SCRIPT), args[0], "--state", str(state), "--repo", "o/r", *args[1:]],
                       capture_output=True, text=True, env=env, input=stdin, timeout=20)
    assert TOKEN not in p.stdout + p.stderr, "the token was printed"
    return p


def pr(**extra: object) -> dict:
    return {"number": 9, "html_url": "u", "state": "open", "merged": False, "mergeable": True, "mergeable_state": "clean",
            "merge_commit_sha": None, "head": {"sha": SHA}, "base": {"ref": "main"}, **extra}


def test_needs_the_recorded_consent(tmp, port):
    p = call(tmp, port, "pr-read", "--number", "9", adapter="manual")
    assert p.returncode == 2 and "rest" in p.stderr and not Fake.calls, (p.returncode, p.stderr)


def test_open_pr_reads_the_body_from_a_file(tmp, port):
    body = tmp / "body.md"
    body.write_text("Closes #1\n", encoding="utf-8")
    Fake.routes[("POST", "/repos/o/r/pulls")] = (201, pr())
    p = call(tmp, port, "pr-create", "--title", "t", "--head", "b", "--base", "main", "--body-file", str(body))
    assert p.returncode == 0 and json.loads(p.stdout)["number"] == 9, p.stderr
    assert Fake.calls[0][2] == {"title": "t", "head": "b", "base": "main", "body": "Closes #1\n"}
    assert Fake.calls[0][3] == f"Bearer {TOKEN}"


def test_read_polls_until_mergeable_is_known(tmp, port):
    Fake.routes[("GET", "/repos/o/r/pulls/9")] = (200, ["seq", pr(mergeable=None), pr(mergeable=None), pr()])
    p = call(tmp, port, "pr-read", "--number", "9")
    assert json.loads(p.stdout)["mergeable"] is True and len(Fake.calls) == 3, p.stdout


def test_merge_sends_the_head_and_reads_back(tmp, port):
    Fake.routes[("PUT", "/repos/o/r/pulls/9/merge")] = (200, {"merged": True})
    Fake.routes[("GET", "/repos/o/r/pulls/9")] = (200, pr(merged=True, state="closed", merge_commit_sha="c" * 40))
    p = call(tmp, port, "pr-merge", "--number", "9", "--head-sha", SHA, "--method", "squash", "--title", "T (#9)")
    assert p.returncode == 0 and json.loads(p.stdout)["mergeSha"] == "c" * 40, p.stderr
    assert Fake.calls[0][2] == {"sha": SHA, "merge_method": "squash", "commit_title": "T (#9)"}, Fake.calls[0]


def test_stale_head_or_missing_sha_does_not_merge(tmp, port):
    Fake.routes[("PUT", "/repos/o/r/pulls/9/merge")] = (409, {"message": "Head branch was modified"})
    p = call(tmp, port, "pr-merge", "--number", "9", "--head-sha", SHA, "--method", "squash")
    assert p.returncode == 1 and "409" in p.stderr and "Head branch was modified" in p.stderr, p.stderr
    Fake.calls.clear()
    for bad in (["--method", "squash"], ["--head-sha", "abc", "--method", "squash"], ["--head-sha", SHA]):
        assert call(tmp, port, "pr-merge", "--number", "9", *bad).returncode == 2
    assert not Fake.calls


def test_merge_without_confirmation_fails(tmp, port):
    Fake.routes[("PUT", "/repos/o/r/pulls/9/merge")] = (200, {"merged": True})
    Fake.routes[("GET", "/repos/o/r/pulls/9")] = (200, pr())
    p = call(tmp, port, "pr-merge", "--number", "9", "--head-sha", SHA, "--method", "squash")
    assert p.returncode == 1 and "not confirmed" in p.stderr, (p.returncode, p.stderr)


def test_a_merge_survives_a_failed_read_back(tmp, port):
    Fake.routes[("PUT", "/repos/o/r/pulls/9/merge")] = (200, {"merged": True})
    Fake.routes[("GET", "/repos/o/r/pulls/9")] = (502, {"message": "Bad Gateway"})
    p = call(tmp, port, "pr-merge", "--number", "9", "--head-sha", SHA, "--method", "squash")
    assert p.returncode == 4 and "unknown" in p.stderr, (p.returncode, p.stderr)


def test_a_dropped_write_is_unknown_not_refused(tmp, port):
    body = tmp / "b.md"
    body.write_text("x", encoding="utf-8")
    for status in (0, 502):
        Fake.routes[("POST", "/repos/o/r/issues")] = (status, {})
        p = call(tmp, port, "issue-create", "--title", "t", "--body-file", str(body))
        assert p.returncode == 4 and "before you retry" in p.stderr, (status, p.returncode, p.stderr)
    assert len(Fake.calls) == 2, "a write was retried"


def test_an_accepted_write_with_an_unreadable_answer_is_unknown(tmp, port):
    body = tmp / "b.md"
    body.write_text("x", encoding="utf-8")
    Fake.routes[("POST", "/repos/o/r/issues")] = (201, "cut")
    p = call(tmp, port, "issue-create", "--title", "t", "--body-file", str(body))
    assert p.returncode == 4 and "before you retry" in p.stderr, (p.returncode, p.stdout, p.stderr)


def test_an_empty_body_file_is_refused(tmp, port):
    body = tmp / "b.md"
    body.write_text(" \n", encoding="utf-8")
    p = call(tmp, port, "pr-update", "--number", "9", "--body-file", str(body))
    assert p.returncode == 2 and "empty" in p.stderr and not Fake.calls, p.stderr


def test_a_repo_the_user_agreed_to_needs_no_remote(tmp, port):
    Fake.routes[("GET", "/repos/x/y/pulls/9")] = (200, pr())
    assert call(tmp, port, "pr-read", "--number", "9", "--repo", "x/y", agreed=["X/y"]).returncode == 0
    Fake.routes[("GET", "/repos/k/l/pulls/9")] = (200, pr())
    assert call(tmp, port, "pr-read", "--number", "9", "--repo", "k/l").returncode == 0, "ssh.github.com remote"


def test_body_is_read_and_updated(tmp, port):
    Fake.routes[("GET", "/repos/o/r/pulls/9")] = (200, pr(body="Closes #1"))
    Fake.routes[("PATCH", "/repos/o/r/pulls/9")] = (200, pr(body="new", base={"ref": "dev"}))
    assert json.loads(call(tmp, port, "pr-read", "--number", "9").stdout)["body"] == "Closes #1"
    body = tmp / "b.md"
    body.write_text("new", encoding="utf-8")
    p = call(tmp, port, "pr-update", "--number", "9", "--body-file", str(body), "--base", "dev")
    assert p.returncode == 0 and Fake.calls[-1][2] == {"body": "new", "base": "dev"}, (p.stderr, Fake.calls[-1])
    assert call(tmp, port, "pr-update", "--number", "9").returncode == 2


def test_only_a_remote_of_this_checkout(tmp, port):
    for repo in ("o/other", "x/y"):
        p = call(tmp, port, "pr-read", "--number", "9", "--repo", repo)
        assert p.returncode == 2 and "remote" in p.stderr and not Fake.calls, (repo, p.stderr)
    Fake.routes[("GET", "/repos/up/stream/pulls/9")] = (200, pr())
    assert call(tmp, port, "pr-read", "--number", "9", "--repo", "up/stream").returncode == 0


def test_issues(tmp, port):
    body = tmp / "b.md"
    body.write_text("x", encoding="utf-8")
    Fake.routes[("POST", "/repos/o/r/issues")] = (201, {"number": 3, "html_url": "i", "state": "open", "title": "t"})
    Fake.routes[("GET", "/repos/o/r/issues?state=open&per_page=100&page=1")] = (200, [
        {"number": 3, "title": "t", "state": "open", "html_url": "i"},
        {"number": 4, "title": "a PR", "state": "open", "html_url": "p", "pull_request": {}}])
    assert json.loads(call(tmp, port, "issue-create", "--title", "t", "--body-file", str(body)).stdout)["number"] == 3
    assert [i["number"] for i in json.loads(call(tmp, port, "issue-list").stdout)] == [3]


def test_bad_repo_is_refused(tmp, port):
    p = call(tmp, port, "pr-read", "--number", "9", "--repo", "../x")
    assert p.returncode == 2 and not Fake.calls


def test_override_must_be_loopback(tmp, port):
    env = {**os.environ, "SHIP_CYCLE_TEST_API": "http://example.com"}
    state = tmp / "s.json"
    state.write_text('{"env":{"host":{"adapter":"rest"}}}', encoding="utf-8")
    p = subprocess.run(["node", str(SCRIPT), "pr-read", "--state", str(state), "--repo", "o/r", "--number", "9"],
                       capture_output=True, text=True, env=env, timeout=20)
    assert p.returncode == 2 and "loopback" in p.stderr, p.stderr


def main() -> int:
    if os.name == "nt" or not shutil.which("node"):
        print("skip - needs node and a POSIX shell")
        return 1 if os.environ.get("CI") and os.name != "nt" else 0
    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    failed = 0
    tests = {k: v for k, v in globals().items() if k.startswith("test_")}
    for name, test in tests.items():
        Fake.calls, Fake.routes = [], {}
        with tempfile.TemporaryDirectory(prefix="scdk host ") as tmp:
            try:
                test(Path(tmp), server.server_port)
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
    server.shutdown()
    print(f"{'FAIL' if failed else 'ok'} - {len(tests) - failed}/{len(tests)} code-host tests")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
