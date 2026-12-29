#!/usr/bin/env python3
"""Behaviour test for scripts/heavy-run.sh (#201): slot, run-time limit, holder info. Needs bash, flock and timeout."""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "heavy-run.sh"


def run(lock: Path, *cmd: str, **env: str) -> subprocess.CompletedProcess:
    full = {k: v for k, v in os.environ.items() if not k.startswith(("HEAVY_", "SC_HEAVY", "HEADROOM"))}
    return subprocess.run(["bash", str(SCRIPT), *cmd], env={**full, "LOCK": str(lock), **env},
                          capture_output=True, text=True, timeout=40)


def test_own_exit_code(lock):
    for code in (0, 3, 124):
        assert run(lock, "bash", "-c", f"exit {code}").returncode == code


def test_unset_lock(lock):
    p = subprocess.run(["bash", str(SCRIPT), "true"], env={"PATH": os.environ["PATH"]}, capture_output=True)
    assert p.returncode == 98


def test_hung_job_is_ended_and_slot_freed(lock):
    child = lock.parent / "child"
    start = time.monotonic()
    p = run(lock, "bash", "-c", f"sleep 60 & echo $! > '{child}'; wait", HEAVY_MAX="1", HEAVY_GRACE="1")
    assert p.returncode == 96 and "not run" in p.stderr, (p.returncode, p.stderr)
    assert time.monotonic() - start < 10
    time.sleep(0.2)
    assert not alive(int(child.read_text())), "the job's child is still running"
    assert run(lock, "true", HEAVY_WAIT="0").returncode == 0, "slot still held"


def test_waiter_names_the_holder(lock):
    held = subprocess.Popen(["bash", str(SCRIPT), "sleep", "20"], start_new_session=True,
                            env={**os.environ, "LOCK": str(lock), "HEAVY_MAX": "1800"})
    try:
        for _ in range(50):
            if Path(f"{lock}.1.info").exists():
                break
            time.sleep(0.05)
        p = run(lock, "true", HEAVY_WAIT="0")
        assert p.returncode == 99, p.returncode
        assert "held by sleep" in p.stderr and "limit 30 min" in p.stderr, p.stderr
    finally:
        held.terminate()
        held.wait()


def alive(pid: int) -> bool:
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


def started(lock: Path, **env: str) -> tuple[subprocess.Popen, int]:
    """A wrapper whose job has written its PID, and that PID."""
    child = lock.parent / "job"
    held = subprocess.Popen(["bash", str(SCRIPT), "bash", "-c", f"echo $$ > '{child}'; exec sleep 25"],
                            env={**os.environ, "LOCK": str(lock), **env})
    for _ in range(100):
        if child.exists() and child.read_text().strip():
            return held, int(child.read_text())
        time.sleep(0.05)
    raise AssertionError("the job did not start")


def test_ending_the_wrapper_ends_the_job(lock):
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        held, job = started(lock)
        held.send_signal(sig)
        assert held.wait(10) == 128 + sig, held.returncode
        assert not alive(job), f"{sig}: the job outlived the wrapper"
        assert run(lock, "true", HEAVY_WAIT="0").returncode == 0
        (lock.parent / "job").unlink()


def test_a_killed_wrapper_keeps_the_slot_while_the_job_runs(lock):
    held, job = started(lock)
    held.kill()
    held.wait()
    try:
        assert alive(job) and run(lock, "true", HEAVY_WAIT="0").returncode == 99, "slot freed under a running job"
    finally:
        os.kill(int(Path(f"{lock}.1.info").read_text().split()[2]), signal.SIGTERM)  # the PID the doc tells us to use
    for _ in range(60):
        if not alive(job):
            break
        time.sleep(0.05)
    assert not alive(job), "the recorded PID does not end the job"
    assert run(lock, "true", HEAVY_WAIT="1").returncode == 0


def test_a_child_that_ignores_term_is_ended_too(lock):
    child = lock.parent / "child"
    p = run(lock, "bash", "-c", f"(trap '' TERM; echo $BASHPID > '{child}'; sleep 25 & wait; sleep 25) & sleep 25",
            HEAVY_MAX="1", HEAVY_GRACE="1")
    assert p.returncode == 96, p.returncode
    assert not alive(int(child.read_text())), "a TERM-ignoring child survived"


def test_stdin_reaches_the_job_and_the_lock_fd_does_not(lock):
    p = subprocess.run(["bash", str(SCRIPT), "bash", "-c", "cat; ls -l /proc/$$/fd | grep -c lock"], input="in\n",
                       env={**os.environ, "LOCK": str(lock)}, capture_output=True, text=True, timeout=20)
    assert p.stdout == "in\n0\n", p.stdout


def test_info_is_removed_and_nesting_runs(lock):
    p = run(lock, "bash", str(SCRIPT), "bash", "-c", "exit 5")
    assert p.returncode == 5, (p.returncode, p.stderr)
    assert not Path(f"{lock}.1.info").exists()


def test_no_command_is_not_a_pass(lock):
    assert run(lock).returncode == 98


def test_limit_off(lock):
    assert run(lock, "bash", "-c", "sleep 1.2; exit 4", HEAVY_MAX="0").returncode == 4


def test_bad_limit_is_refused(lock):
    assert run(lock, "true", HEAVY_MAX="30m").returncode == 98
    assert run(lock, "true", HEAVY_WAIT="9m").returncode == 98


def main() -> int:
    missing = [t for t in ("bash", "flock", "timeout") if not shutil.which(t)]
    if os.name == "nt" or missing:
        print(f"skip - needs {', '.join(missing) or 'a POSIX host'}")
        return 0
    failed = 0
    tests = {k: v for k, v in globals().items() if k.startswith("test_")}
    for name, test in tests.items():
        with tempfile.TemporaryDirectory(prefix="scdk heavy ") as tmp:
            try:
                test(Path(tmp) / "lock")
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
    print(f"{'FAIL' if failed else 'ok'} - {len(tests) - failed}/{len(tests)} heavy-run tests")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
