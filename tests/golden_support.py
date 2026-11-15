"""Shared helpers for the walking-skeleton tests (T-013)."""

import signal
from pathlib import Path

from pycli_scaffold import cli

TESTS = Path(__file__).resolve().parent
FIXTURES = TESTS / "fixtures" / "specs"
GOLDEN = TESTS / "golden"

#: fixture file -> (golden directory, project folder, package)
CASES = {
    "filetool.yaml": ("filetool", "filetool", "filetool"),
    "oneshot.yaml": ("oneshot", "oneshot", "oneshot"),
    "all_shapes.yaml": ("my_tool", "my-tool", "my_tool"),
}

EIGHT_FILES = {
    "README.md",
    "pyproject.toml",
    "src/{pkg}/__init__.py",
    "src/{pkg}/__main__.py",
    "src/{pkg}/cli.py",
    "src/{pkg}/models.py",
    "src/{pkg}/handlers.py",
    "tests/test_cli.py",
}


def tree(root: Path) -> dict:
    """Map each relative POSIX path under *root* to its bytes."""
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def generate(fixture: str, cwd: Path) -> int:
    """Run the CLI on a fixture with *cwd* as the working directory."""
    import os

    previous = os.getcwd()
    os.chdir(cwd)
    try:
        return cli.main([str(FIXTURES / fixture)])
    finally:
        os.chdir(previous)


def restore_mask():
    return signal.pthread_sigmask(signal.SIG_BLOCK, [])
