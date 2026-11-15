"""Tests for writer.py (T-011). Covers REQ-021..024, AC-017, AC-018 (writer side), AC-028, AC-039, AC-041."""

import ast
import errno
import os
import signal
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from pycli_scaffold import writer
from pycli_scaffold.model import RenderedProject

BLOCKED = {signal.SIGINT, signal.SIGTERM, signal.SIGHUP}

FILES = (
    ("pyproject.toml", b"[project]\n"),
    ("README.md", b"# filetool\n"),
    ("src/filetool/__init__.py", b""),
    ("src/filetool/cli.py", b"print('hi')\n"),
    ("src/filetool/handlers.py", b"# handlers\n"),
    ("src/filetool/models.py", b"# models\n"),
    ("tests/test_cli.py", b"def test_x():\n    pass\n"),
    (".gitignore", b".venv/\n"),
)


def _project(folder="filetool", files=FILES):
    return RenderedProject(folder_name=folder, files=files)


def _leftovers(cwd: Path):
    return [p.name for p in cwd.iterdir() if p.name.startswith(".pycli-scaffold-")]


@pytest.fixture(autouse=True)
def _restore_signal_mask():
    """The writer leaves the mask blocked after a commit; restore it per test."""
    saved = signal.pthread_sigmask(signal.SIG_BLOCK, [])
    yield
    signal.pthread_sigmask(signal.SIG_SETMASK, saved)


# --- success ----------------------------------------------------------------

def test_success_creates_exact_paths_and_bytes(tmp_path):
    target = writer.write(_project(), tmp_path, umask=0o022)
    assert target == tmp_path / "filetool"
    for relative, data in FILES:
        path = tmp_path / "filetool" / relative
        assert path.read_bytes() == data
    created = sorted(
        str(p.relative_to(target)) for p in target.rglob("*") if p.is_file()
    )
    assert created == sorted(relative for relative, _ in FILES)
    assert _leftovers(tmp_path) == []


def test_modes_follow_umask(tmp_path):
    writer.write(_project(), tmp_path, umask=0o022)
    target = tmp_path / "filetool"
    assert stat.S_IMODE(os.stat(target).st_mode) == 0o755
    assert stat.S_IMODE(os.stat(target / "README.md").st_mode) == 0o644


def test_modes_follow_stricter_umask(tmp_path):
    writer.write(_project(), tmp_path, umask=0o077)
    target = tmp_path / "filetool"
    assert stat.S_IMODE(os.stat(target).st_mode) == 0o700
    assert stat.S_IMODE(os.stat(target / "README.md").st_mode) == 0o600


def test_success_leaves_signals_blocked_in_subprocess(tmp_path):
    code = (
        "import signal, sys\n"
        "from pathlib import Path\n"
        "from pycli_scaffold import writer\n"
        "from pycli_scaffold.model import RenderedProject\n"
        "files = (('p/a.txt', b'x'),)\n"
        "writer.write(RenderedProject(folder_name='p', files=files), Path(sys.argv[1]), 0o022)\n"
        "mask = signal.pthread_sigmask(signal.SIG_BLOCK, [])\n"
        "print(sorted(int(s) for s in mask))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    printed = result.stdout.strip().splitlines()[-1]
    blocked = ast.literal_eval(printed)
    assert {int(s) for s in BLOCKED} <= set(blocked)


# --- refusal of existing targets ---------------------------------------------

def test_existing_folder_refused_and_unchanged(tmp_path):
    existing = tmp_path / "filetool"
    existing.mkdir()
    (existing / "keep.txt").write_bytes(b"keep")
    with pytest.raises(writer.OutputExists):
        writer.write(_project(), tmp_path, umask=0o022)
    assert (existing / "keep.txt").read_bytes() == b"keep"
    assert _leftovers(tmp_path) == []


def test_existing_regular_file_refused_and_unchanged(tmp_path):
    existing = tmp_path / "filetool"
    existing.write_bytes(b"file")
    with pytest.raises(writer.OutputExists):
        writer.write(_project(), tmp_path, umask=0o022)
    assert existing.read_bytes() == b"file"
    assert _leftovers(tmp_path) == []


def test_symlink_to_folder_refused_and_unchanged(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "filetool"
    link.symlink_to(real, target_is_directory=True)
    with pytest.raises(writer.OutputExists):
        writer.write(_project(), tmp_path, umask=0o022)
    assert link.is_symlink()
    assert list(real.iterdir()) == []
    assert _leftovers(tmp_path) == []


def test_fifo_refused_and_unchanged(tmp_path):
    fifo = tmp_path / "filetool"
    os.mkfifo(fifo)
    with pytest.raises(writer.OutputExists):
        writer.write(_project(), tmp_path, umask=0o022)
    assert stat.S_ISFIFO(os.stat(fifo).st_mode)
    assert _leftovers(tmp_path) == []


# --- failure cleanup ----------------------------------------------------------

def test_injected_write_error_leaves_no_temp_folder(tmp_path, monkeypatch):
    calls = {"n": 0}
    real_write = writer._write_file

    def failing(path, data):
        calls["n"] += 1
        if calls["n"] == 3:
            raise OSError(errno.ENOSPC, "No space left on device")
        real_write(path, data)

    monkeypatch.setattr(writer, "_write_file", failing)
    with pytest.raises(writer.WriteFailed) as info:
        writer.write(_project(), tmp_path, umask=0o022)
    assert info.value.leftover is None
    assert "No space left on device" in info.value.reason
    assert not (tmp_path / "filetool").exists()
    assert _leftovers(tmp_path) == []
    assert BLOCKED.isdisjoint(signal.pthread_sigmask(signal.SIG_BLOCK, []))


def test_simulated_rename_eexist_is_output_exists_and_cleans_up(tmp_path, monkeypatch):
    def failing_rename(src, dst):
        raise OSError(errno.EEXIST, "File exists")

    monkeypatch.setattr(writer.os, "rename", failing_rename)
    with pytest.raises(writer.OutputExists):
        writer.write(_project(), tmp_path, umask=0o022)
    assert _leftovers(tmp_path) == []
    assert not (tmp_path / "filetool").exists()


def test_other_rename_errno_is_write_failed(tmp_path, monkeypatch):
    def failing_rename(src, dst):
        raise OSError(errno.EXDEV, "Cross-device link")

    monkeypatch.setattr(writer.os, "rename", failing_rename)
    with pytest.raises(writer.WriteFailed) as info:
        writer.write(_project(), tmp_path, umask=0o022)
    assert info.value.operation == "rename into place"
    assert _leftovers(tmp_path) == []


def test_keyboard_interrupt_during_write_cleans_up_and_reraises(tmp_path, monkeypatch):
    def interrupted(path, data):
        raise KeyboardInterrupt

    monkeypatch.setattr(writer, "_write_file", interrupted)
    with pytest.raises(KeyboardInterrupt):
        writer.write(_project(), tmp_path, umask=0o022)
    assert _leftovers(tmp_path) == []
    assert not (tmp_path / "filetool").exists()


def test_cleanup_failure_reports_leftover(tmp_path, monkeypatch):
    def failing_write(path, data):
        raise OSError(errno.EIO, "I/O error")

    def failing_rmtree(path, *args, **kwargs):
        raise OSError(errno.EIO, "cannot remove")

    monkeypatch.setattr(writer, "_write_file", failing_write)
    monkeypatch.setattr(writer.shutil, "rmtree", failing_rmtree)
    with pytest.raises(writer.WriteFailed) as info:
        writer.write(_project(), tmp_path, umask=0o022)
    assert info.value.leftover is not None
    assert Path(info.value.leftover).name.startswith(".pycli-scaffold-")
    # Clean up the leftover so the test directory stays tidy.
    monkeypatch.undo()
    shutil.rmtree(info.value.leftover)


def test_refuses_names_that_are_not_relative_is_enforced_by_model():
    with pytest.raises(ValueError):
        RenderedProject(folder_name="filetool", files=(("../x", b""),))
