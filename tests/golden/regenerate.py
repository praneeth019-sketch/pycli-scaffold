"""Regenerate the golden trees from the reviewed CLI output (T-013).

Run from the repository root after a reviewed change to the generated shapes:

    uv run --locked --python 3.14 python tests/golden/regenerate.py

Each fixture is run through ``pycli_scaffold.cli.main`` in an empty temporary
directory, and the produced project is copied to ``tests/golden/<package>/``.
Do not edit golden files by hand; fix the owning task (T-009 or T-010) instead.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

from pycli_scaffold import cli, loader, naming, validator

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parent / "fixtures" / "specs"
FIXTURE_NAMES = ("filetool.yaml", "oneshot.yaml", "all_shapes.yaml")


def golden_key(fixture: Path) -> str:
    """The golden directory name: the tool's package (underscore) name."""
    result = loader.load(fixture)
    spec = validator.validate(result.tree, result.tagged_nodes)
    if isinstance(spec, list):
        raise SystemExit(f"{fixture.name} is not a valid spec: {spec}")
    return naming.derive_tool(spec.tool.name).package


def generate(fixture: Path, scratch: Path) -> Path:
    """Run the CLI on *fixture* in *scratch* and return the created project folder."""
    previous = os.getcwd()
    os.chdir(scratch)
    try:
        code = cli.main([str(fixture)])
    finally:
        os.chdir(previous)
    if code != cli.EXIT_OK:
        raise SystemExit(f"CLI exited {code} for {fixture.name}")
    folder = naming.derive_tool(loader_spec_name(fixture)).folder
    return scratch / folder


def loader_spec_name(fixture: Path) -> str:
    result = loader.load(fixture)
    spec = validator.validate(result.tree, result.tagged_nodes)
    return spec.tool.name


def main() -> int:
    for name in FIXTURE_NAMES:
        fixture = FIXTURES / name
        key = golden_key(fixture)
        with tempfile.TemporaryDirectory() as scratch_name:
            project = generate(fixture, Path(scratch_name))
            destination = HERE / key
            if destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(project, destination)
        print(f"{name} -> tests/golden/{key}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
