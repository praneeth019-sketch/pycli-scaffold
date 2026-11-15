"""Installed-build checks: wheel metadata and ``--readme`` (T-022, AC-034, AC-035).

Builds the wheel into a temporary directory (never into the repository),
installs it into a fresh uv virtual environment, and checks the installed
``--readme`` output against the repository README.
"""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from support import HARNESS, clean_env, uv_executable

REPO = Path(__file__).resolve().parent.parent.parent
README = REPO / "README.md"
AUDIT = str(HARNESS / "audit_readme.py")


def _run(args, cwd, env=None):
    return subprocess.run(args, cwd=cwd, capture_output=True, env=env or clean_env())


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    scratch = tmp_path_factory.mktemp("t022")
    dist = scratch / "dist"
    build = subprocess.run(
        [uv_executable(), "build", "--wheel", "--out-dir", str(dist)],
        cwd=REPO,
        capture_output=True,
        text=True,
        env=clean_env(),
    )
    assert build.returncode == 0, build.stderr
    wheels = list(dist.glob("pycli_scaffold-*.whl"))
    assert len(wheels) == 1, wheels
    venv = scratch / "venv"
    create = _run([uv_executable(), "venv", "--python", "3.10", str(venv)], scratch)
    assert create.returncode == 0, create.stderr
    python = venv / "bin" / "python"
    install = _run([uv_executable(), "pip", "install", "--python", str(python), str(wheels[0])], scratch)
    assert install.returncode == 0, install.stderr
    return {"wheel": wheels[0], "python": python, "scripts": venv / "bin"}


def test_wheel_requires_python_3_10_or_newer(installed):
    with zipfile.ZipFile(installed["wheel"]) as archive:
        metadata = next(n for n in archive.namelist() if n.endswith(".dist-info/METADATA"))
        text = archive.read(metadata).decode("utf-8")
    assert "Requires-Python: >=3.10" in text


def test_installed_readme_equals_repository_readme(installed, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    result = _run([str(installed["scripts"] / "pycli-scaffold"), "--readme"], empty)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert result.stdout == README.read_bytes()
    assert list(empty.iterdir()) == []


def test_readme_under_audit_hook_opens_no_file_in_working_directory(installed, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    events = tmp_path / "events.txt"
    result = _run([str(installed["python"]), AUDIT, str(events)], work)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert list(work.iterdir()) == []
    opened = [line for line in events.read_text(encoding="utf-8").splitlines() if line]
    inside = [p for p in opened if str(work) in p]
    assert inside == [], inside


def test_source_checkout_readme_equals_repository_readme(tmp_path):
    # A stale editable install could hold an old README; refresh it first.
    refresh = _run(
        [uv_executable(), "sync", "--locked", "--reinstall-package", "pycli-scaffold", "--python", "3.10"],
        REPO,
    )
    assert refresh.returncode == 0, refresh.stderr.decode("utf-8", "replace")
    result = _run(
        [uv_executable(), "run", "--project", str(REPO), "--locked", "--python", "3.10",
         "pycli-scaffold", "--readme"],
        tmp_path,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert result.stdout == README.read_bytes()
