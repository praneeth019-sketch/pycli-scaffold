"""Tests for render_project.py and render.py (T-009). Hand-built Spec objects."""

import ast
import sys
from pathlib import Path

import pytest

from pycli_scaffold import encoders, render, render_project
from pycli_scaffold.model import Argument, Command, Missing, Spec, Tool

if sys.version_info >= (3, 11):
    import tomllib
else:  # Python 3.10: tomli is a dev dependency
    import tomli as tomllib


def _spec(commands, tool_name="filetool", description="A tool."):
    return Spec(tool=Tool(name=tool_name, description=description), commands=tuple(commands))


def _filetool():
    copy = Command(
        name="copy",
        description="Copy a file.",
        arguments=(
            Argument("src", "str", "Source path.", True, Missing),
            Argument("dst", "str", "Destination path.", True, Missing),
            Argument("retries", "int", "Retry count.", False, 3),
            Argument("overwrite", "bool", "Overwrite it.", False, Missing),
        ),
    )
    listing = Command(
        name="list",
        description="List files.",
        arguments=(Argument("directory", "str", "Folder.", True, Missing),),
    )
    return _spec([copy, listing])


def _files(spec):
    return dict(render.render_project_files(spec))


def _text(spec, path):
    return _files(spec)[path].decode("utf-8")


# --- file set and shape -----------------------------------------------------

def test_seven_project_files_in_fixed_order():
    paths = [path for path, _ in render.render_project_files(_filetool())]
    assert paths == [
        "pyproject.toml",
        "src/filetool/__init__.py",
        "src/filetool/__main__.py",
        "src/filetool/cli.py",
        "src/filetool/models.py",
        "src/filetool/handlers.py",
        "tests/test_cli.py",
    ]


def test_render_assembles_eight_files_in_fixed_order():
    project = render.render(_filetool())
    paths = [path for path, _ in project.files]
    assert paths[-1] == "README.md"
    assert len(paths) == 8
    assert project.folder_name == "filetool"


def test_every_generated_file_ends_with_one_newline_and_is_lf():
    for path, data in render.render_project_files(_filetool()):
        if path.endswith("__init__.py"):
            assert data == b""
            continue
        assert data.endswith(b"\n")
        assert not data.endswith(b"\n\n")
        assert b"\r" not in data


def test_python_files_parse():
    for path, data in render.render_project_files(_filetool()):
        if path.endswith(".py"):
            ast.parse(data.decode("utf-8"), filename=path)


def test_pyproject_parses_and_matches_shape():
    data = tomllib.loads(_text(_filetool(), "pyproject.toml"))
    assert data["project"]["name"] == "filetool"
    assert data["project"]["version"] == "0.1.0"
    assert data["project"]["description"] == "A tool."
    assert data["project"]["readme"] == "README.md"
    assert data["project"]["requires-python"] == ">=3.10"
    assert data["project"]["dependencies"] == ["typer>=0.29.1,<0.30"]
    assert data["project"]["scripts"] == {"filetool": "filetool.cli:app"}
    assert data["dependency-groups"]["dev"] == ["pytest>=9.2,<10"]
    assert data["build-system"]["requires"] == ["uv_build>=0.13.8,<0.14"]
    assert data["build-system"]["build-backend"] == "uv_build"


def test_pyproject_description_is_one_line():
    spec = _spec([Command("run", "d", ())], description="line one\nline   two")
    data = tomllib.loads(_text(spec, "pyproject.toml"))
    assert data["project"]["description"] == "line one line two"


def test_folder_and_package_for_underscore_tool():
    spec = _spec([Command("run", "d", ())], tool_name="my_tool")
    files = _files(spec)
    assert "src/my_tool/cli.py" in files
    assert b'"my_tool.cli:app"' in files["pyproject.toml"]
    assert b"my-tool = " in files["pyproject.toml"]


# --- models.py ----------------------------------------------------------------

def test_models_fields_follow_rules():
    text = _text(_filetool(), "src/filetool/models.py")
    assert "class CopyInput:" in text
    assert "    src: str\n" in text
    assert "    retries: int = 3\n" in text
    assert "    overwrite: bool = False\n" in text
    assert "class ListInput:" in text


def test_optional_without_default_is_none():
    spec = _spec([Command("run", "d", (Argument("label", "str", "L.", False, Missing),))])
    assert "    label: str | None = None" in _text(spec, "src/filetool/models.py")


def test_argument_less_command_has_pass():
    spec = _spec([Command("copy_all", "d", ())])
    text = _text(spec, "src/filetool/models.py")
    assert "class CopyAllInput:" in text
    assert "    pass" in text


def test_required_after_optional_is_valid_python():
    spec = _spec(
        [
            Command(
                "run",
                "d",
                (
                    Argument("limit", "int", "L.", False, 10),
                    Argument("directory", "str", "D.", True, Missing),
                ),
            )
        ]
    )
    ast.parse(_text(spec, "src/filetool/models.py"))
    ast.parse(_text(spec, "src/filetool/cli.py"))


def test_float_default_literals():
    spec = _spec(
        [Command("run", "d", (Argument("scale", "float", "S.", False, 2.0),
                              Argument("big", "float", "B.", False, 1e300)))]
    )
    cli = _text(spec, "src/filetool/cli.py")
    assert 'typer.Option(2.0, "--scale"' in cli
    assert 'typer.Option(1e+300, "--big"' in cli


# --- cli.py ------------------------------------------------------------------

def test_cli_has_callback_and_commands():
    text = _text(_filetool(), "src/filetool/cli.py")
    assert "@app.callback()" in text
    assert "def main() -> None:" in text
    assert '@app.command(name="copy", help="Copy a file.")' in text
    assert '@app.command(name="list", help="List files.")' in text
    assert "typer.Typer(help=\"A tool.\", rich_markup_mode=None, add_completion=False)" in text


def test_option_forms():
    text = _text(_filetool(), "src/filetool/cli.py")
    assert 'src: str = typer.Option(..., "--src", help="Source path.")' in text
    assert 'retries: int = typer.Option(3, "--retries", help="Retry count.")' in text
    assert 'overwrite: bool = typer.Option(False, "--overwrite", help="Overwrite it.")' in text
    assert "--no-" not in text


def test_underscore_argument_becomes_hyphen_option():
    spec = _spec([Command("run", "d", (Argument("dry_run", "bool", "D.", False, Missing),))])
    text = _text(spec, "src/filetool/cli.py")
    assert '"--dry-run"' in text
    assert "def run(\n    dry_run: bool" in text


def test_underscore_command_uses_hyphen_cli_name_and_function_name():
    spec = _spec([Command("list_files", "d", ())])
    text = _text(spec, "src/filetool/cli.py")
    assert '@app.command(name="list-files", help="d")' in text
    assert "def list_files() -> None:" in text
    assert "handlers.list_files(models.ListFilesInput())" in text


def test_argument_less_command_call_has_no_arguments():
    spec = _spec([Command("copy_all", "d", ())])
    assert "handlers.copy_all(models.CopyAllInput())" in _text(spec, "src/filetool/cli.py")


def test_handler_call_uses_keywords():
    text = _text(_filetool(), "src/filetool/cli.py")
    assert "handlers.copy(models.CopyInput(src=src, dst=dst, retries=retries, overwrite=overwrite))" in text


def test_description_with_quotes_and_braces_is_a_literal():
    description = 'Use "quotes", {braces} and \\ backslash.'
    spec = _spec([Command("run", description, ())], description=description)
    text = _text(spec, "src/filetool/cli.py")
    literal = encoders.py_str(description)
    assert literal in text
    assert ast.literal_eval(literal) == description
    assert description not in text.replace(literal, "")


# --- handlers, __main__, __init__ --------------------------------------------

def test_handlers_stub_per_command_in_order():
    text = _text(_filetool(), "src/filetool/handlers.py")
    assert text.startswith("from filetool.models import CopyInput, ListInput\n")
    assert "def copy(args: CopyInput) -> None:\n    raise NotImplementedError\n" in text
    assert text.index("def copy") < text.index("def list")


def test_main_module():
    text = _text(_filetool(), "src/filetool/__main__.py")
    assert "from filetool.cli import app" in text
    assert 'if __name__ == "__main__":' in text
    assert '    app(prog_name="filetool")' in text


def test_init_module_is_empty():
    assert _files(_filetool())["src/filetool/__init__.py"] == b""


# --- tests/test_cli.py ---------------------------------------------------------

def test_test_cli_one_skipped_test_per_command():
    text = _text(_filetool(), "tests/test_cli.py")
    assert text.count('@pytest.mark.skip(reason="not implemented")') == 2
    assert "def test_copy() -> None:" in text
    assert "def test_list() -> None:" in text
    assert 'runner.invoke(app, ["copy", "--help"])' in text


def test_test_cli_uses_cli_name():
    spec = _spec([Command("list_files", "d", ())])
    assert 'runner.invoke(app, ["list-files", "--help"])' in _text(spec, "tests/test_cli.py")


# --- determinism and sources --------------------------------------------------

def test_render_is_deterministic():
    assert render.render_project_files(_filetool()) == render.render_project_files(_filetool())


def test_no_repr_in_render_project_source():
    source = Path(render_project.__file__).read_text(encoding="utf-8")
    assert "repr(" not in source
