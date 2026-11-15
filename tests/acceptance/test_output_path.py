"""Output-path refusal and write failure through the CLI (T-017).

Covers REQ-021 (exit 4 and cleanup), REQ-022..024, AC-017, AC-018, AC-028, AC-039.
"""

import os
import shutil
import signal
from pathlib import Path

import pytest

from pycli_scaffold import cli, writer
from support import FIXTURES, scaffold, write_spec

ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


def _snapshot(root: Path) -> dict:
    return {
        p.relative_to(root).as_posix(): (p.read_bytes() if p.is_file() else "dir")
        for p in sorted(root.rglob("*"))
    }


def _leftovers(directory: Path):
    return [p.name for p in directory.iterdir() if p.name.startswith(".pycli-scaffold-")]


@pytest.fixture(autouse=True)
def _restore_signal_mask():
    saved = signal.pthread_sigmask(signal.SIG_BLOCK, [])
    yield
    signal.pthread_sigmask(signal.SIG_SETMASK, saved)


def test_empty_directory_creates_project(tmp_path):
    result = scaffold(FIXTURES / "filetool.yaml", tmp_path)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "filetool" / "README.md").is_file()


def test_existing_folder_refused_and_unchanged(tmp_path):
    (tmp_path / "filetool").mkdir()
    (tmp_path / "filetool" / "keep.txt").write_text("keep", encoding="utf-8")
    before = _snapshot(tmp_path)
    result = scaffold(FIXTURES / "filetool.yaml", tmp_path)
    assert result.returncode == 3
    assert "output path './filetool' already exists; nothing written." in result.stderr
    assert _snapshot(tmp_path) == before


def test_existing_regular_file_refused_and_unchanged(tmp_path):
    (tmp_path / "filetool").write_text("file", encoding="utf-8")
    before = _snapshot(tmp_path)
    result = scaffold(FIXTURES / "filetool.yaml", tmp_path)
    assert result.returncode == 3
    assert _snapshot(tmp_path) == before


def test_existing_symlink_to_folder_refused_and_unchanged(tmp_path):
    target = tmp_path / "elsewhere"
    target.mkdir()
    (target / "data.txt").write_text("data", encoding="utf-8")
    (tmp_path / "filetool").symlink_to(target, target_is_directory=True)
    before = _snapshot(tmp_path)
    result = scaffold(FIXTURES / "filetool.yaml", tmp_path)
    assert result.returncode == 3
    assert (tmp_path / "filetool").is_symlink()
    assert _snapshot(tmp_path) == before


def test_invalid_spec_with_existing_folder_exits_one_and_folder_unchanged(tmp_path):
    (tmp_path / "filetool").mkdir()
    (tmp_path / "filetool" / "keep.txt").write_text("keep", encoding="utf-8")
    spec = write_spec(tmp_path, "tool:\n  name: filetool\n  description: d\ncommands: []\n")
    before = _snapshot(tmp_path)
    result = scaffold(Path(spec.name), tmp_path)
    assert result.returncode == 1
    assert _snapshot(tmp_path) == before


def test_second_run_with_different_spec_refused(tmp_path):
    first = scaffold(FIXTURES / "filetool.yaml", tmp_path)
    assert first.returncode == 0, first.stderr
    before = _snapshot(tmp_path / "filetool")
    other = write_spec(
        tmp_path,
        (FIXTURES / "filetool.yaml").read_text(encoding="utf-8").replace("A small file utility", "Changed"),
        name="other.yaml",
    )
    second = scaffold(Path(other.name), tmp_path)
    assert second.returncode == 3
    assert _snapshot(tmp_path / "filetool") == before


@pytest.mark.skipif(ROOT, reason="permission bits are not enforced for root")
def test_unwritable_directory_exits_four_and_leaves_nothing(tmp_path):
    work = tmp_path / "locked"
    work.mkdir()
    os.chmod(work, 0o555)
    try:
        result = scaffold(FIXTURES / "filetool.yaml", work)
        assert result.returncode == 4, result.stdout + result.stderr
        assert "cannot create project:" in result.stderr
        assert "nothing written." in result.stderr
    finally:
        os.chmod(work, 0o755)
    assert not (work / "filetool").exists()
    assert _leftovers(work) == []


def test_midway_write_failure_exits_four_and_removes_temp(tmp_path, monkeypatch, capsys):
    real = writer._write_file
    calls = {"n": 0}

    def fail_on_third(path, data):
        calls["n"] += 1
        if calls["n"] == 3:
            raise OSError(28, "No space left on device")
        real(path, data)

    monkeypatch.setattr(writer, "_write_file", fail_on_third)
    monkeypatch.chdir(tmp_path)
    code = cli.main([str(FIXTURES / "filetool.yaml")])
    assert code == cli.EXIT_WRITE_FAILED
    err = capsys.readouterr().err
    assert "cannot create project: write" in err
    assert "nothing written." in err
    assert not (tmp_path / "filetool").exists()
    assert _leftovers(tmp_path) == []
