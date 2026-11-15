"""Shared helpers for the acceptance tests (T-014..T-018).

Subprocesses follow CER-7: the scaffolder console script is taken from
``sys.executable``'s directory, and ``UV_PROJECT_ENVIRONMENT`` is removed from
the child environment when uv runs inside a generated project.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "specs"
HARNESS = Path(__file__).resolve().parent / "harness"


def scaffolder_script() -> str:
    return str(Path(sys.executable).parent / "pycli-scaffold")


def clean_env() -> dict:
    env = dict(os.environ)
    env.pop("UV_PROJECT_ENVIRONMENT", None)
    return env


def uv_executable() -> str:
    found = shutil.which("uv")
    if found is None:
        raise RuntimeError("uv is not on PATH (prerequisite P-1)")
    return found


def scaffold(spec: Path, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [scaffolder_script(), str(spec)],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=clean_env(),
    )


def scaffold_args(args, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [scaffolder_script(), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=clean_env(),
    )


def write_spec(directory: Path, text: str, name: str = "spec.yaml") -> Path:
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


def uv(args, cwd: Path, python: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [uv_executable(), args[0], "--python", python, *args[1:]],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=clean_env(),
    )


def uv_sync(project: Path, python: str) -> subprocess.CompletedProcess:
    return uv(["sync"], project, python)


def uv_run(project: Path, python: str, *args) -> subprocess.CompletedProcess:
    return uv(["run", *args], project, python)


def tree_files(root: Path) -> set:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
