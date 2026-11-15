"""Layout and content checks for the walking skeleton (T-013). Covers AC-011, AC-029, AC-030."""

import ast
import re
import signal

import pytest

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from golden_support import CASES, generate, tree
from pycli_scaffold import cli


@pytest.fixture(autouse=True)
def _restore_signal_mask():
    saved = signal.pthread_sigmask(signal.SIG_BLOCK, [])
    yield
    signal.pthread_sigmask(signal.SIG_SETMASK, saved)


@pytest.fixture(params=sorted(CASES))
def project(request, tmp_path):
    golden_dir, folder, package = CASES[request.param]
    assert generate(request.param, tmp_path) == cli.EXIT_OK
    return {"root": tmp_path / folder, "folder": folder, "package": package, "files": tree(tmp_path / folder)}


def test_folder_and_package_names(project):
    assert project["root"].is_dir()
    assert f"src/{project['package']}/cli.py" in project["files"]


def test_pyproject_requires_python_and_script(project):
    data = tomllib.loads(project["files"]["pyproject.toml"].decode("utf-8"))
    assert data["project"]["requires-python"] == ">=3.10"
    assert data["project"]["scripts"] == {project["folder"]: f"{project['package']}.cli:app"}


def test_every_file_is_lf_with_single_trailing_newline(project):
    for path, data in project["files"].items():
        assert b"\r" not in data, path
        if path.endswith("__init__.py"):
            assert data == b"", path
        else:
            assert data.endswith(b"\n") and not data.endswith(b"\n\n"), path


def test_python_files_parse(project):
    for path, data in project["files"].items():
        if path.endswith(".py"):
            ast.parse(data.decode("utf-8"), filename=path)


def test_list_files_cli_name_is_hyphen_form_when_present(tmp_path):
    assert generate("all_shapes.yaml", tmp_path) == cli.EXIT_OK
    text = (tmp_path / "my-tool" / "src" / "my_tool" / "cli.py").read_text(encoding="utf-8")
    assert '@app.command(name="list-files"' in text
    assert "def list_files(" in text


def test_copy_all_has_no_options(tmp_path):
    assert generate("all_shapes.yaml", tmp_path) == cli.EXIT_OK
    text = (tmp_path / "my-tool" / "src" / "my_tool" / "cli.py").read_text(encoding="utf-8")
    assert "def copy_all() -> None:" in text
    assert "handlers.copy_all(models.CopyAllInput())" in text


def test_optional_and_required_forms_in_all_shapes(tmp_path):
    assert generate("all_shapes.yaml", tmp_path) == cli.EXIT_OK
    models = (tmp_path / "my-tool" / "src" / "my_tool" / "models.py").read_text(encoding="utf-8")
    assert "    label: str | None = None" in models
    assert "    threshold: float = 0.5" in models
    assert "    scale: float = 2.0" in models
    assert "    recursive: bool = False" in models
    cli_text = (tmp_path / "my-tool" / "src" / "my_tool" / "cli.py").read_text(encoding="utf-8")
    assert 'directory: str = typer.Option(..., "--directory"' in cli_text
    assert "--no-" not in cli_text


def test_all_eight_paths_present(project):
    names = set(project["files"])
    assert "README.md" in names and "tests/test_cli.py" in names
    assert len(names) == 8


def test_no_hidden_temp_folder_left(tmp_path):
    assert generate("filetool.yaml", tmp_path) == cli.EXIT_OK
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".pycli-scaffold-")]
