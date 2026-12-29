#!/usr/bin/env python3
"""Behaviour test for scripts/heavy-run.sh (#201): slot, run-time limit, holder info. Needs bash, flock and timeout."""
from __future__ import annotations

import os
import shutil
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
    pid = int(child.read_text())
    try:
        os.kill(pid, 0)
        alive = Path(f"/proc/{pid}/stat").read_text().split()[2] != "Z"
    except (ProcessLookupError, FileNotFoundError):
        alive = False
    assert not alive, "the job's child is still running"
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
        os.killpg(held.pid, 15)  # our own session: the wrapper and its sleep
        held.wait()


def test_info_is_removed_and_nesting_runs(lock):
    p = run(lock, "bash", str(SCRIPT), "bash", "-c", "exit 5")
    assert p.returncode == 5, (p.returncode, p.stderr)
    assert not Path(f"{lock}.1.info").exists()


def test_limit_off(lock):
    assert run(lock, "bash", "-c", "sleep 1.2; exit 4", HEAVY_MAX="0").returncode == 4


def test_bad_limit_is_refused(lock):
    assert run(lock, "true", HEAVY_MAX="30m").returncode == 98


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
