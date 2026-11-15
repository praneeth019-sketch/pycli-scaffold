"""Internal error, signals and post-commit behaviour in a child process (T-018).

POSIX only (DES-003). Signals are sent only to the child PID, never to the
test runner. Covers AC-040, AC-041, REQ-021 cleanup and DES-007 signal rules.
"""

import signal
import subprocess
import sys
from pathlib import Path

import pytest

from support import FIXTURES, HARNESS, clean_env

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals only")

CHILD = str(HARNESS / "child_run.py")


def _child(mode, cwd, spec):
    return subprocess.Popen(
        [sys.executable, CHILD, mode, str(spec)],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=clean_env(),
    )


def _leftovers(directory: Path):
    return [p.name for p in directory.iterdir() if p.name.startswith(".pycli-scaffold-")]


def test_internal_error_exits_five_and_writes_nothing(tmp_path):
    proc = _child("render-raises", tmp_path, FIXTURES / "filetool.yaml")
    out, err = proc.communicate(timeout=60)
    assert proc.returncode == 5, err
    assert "internal error: boom" in err
    assert not (tmp_path / "filetool").exists()
    assert _leftovers(tmp_path) == []


@pytest.mark.parametrize(
    "sig, code",
    [
        (signal.SIGINT, 130),
        (signal.SIGTERM, 143),
        (signal.SIGHUP, 129),
    ],
    ids=["SIGINT", "SIGTERM", "SIGHUP"],
)
def test_signal_during_write_exits_with_code_and_leaves_nothing(tmp_path, sig, code):
    proc = _child("block-in-write", tmp_path, FIXTURES / "filetool.yaml")
    try:
        ready = proc.stdout.readline()
        assert ready.strip() == "READY", proc.stderr.read()
        proc.send_signal(sig)
        out, err = proc.communicate(timeout=60)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.communicate()
    assert proc.returncode == code, err
    assert "interrupted; nothing written." in err
    assert not (tmp_path / "filetool").exists()
    assert _leftovers(tmp_path) == []


def test_signal_after_commit_keeps_exit_zero_and_project(tmp_path):
    proc = _child("signal-after-commit", tmp_path, FIXTURES / "filetool.yaml")
    out, err = proc.communicate(timeout=60)
    assert proc.returncode == 0, err
    assert "Created ./filetool" in out
    assert (tmp_path / "filetool" / "README.md").is_file()
    assert _leftovers(tmp_path) == []
