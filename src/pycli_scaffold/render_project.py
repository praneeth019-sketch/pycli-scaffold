"""Render the seven non-README generated files (T-009).

Shapes follow TECHNICAL_DESIGN.md "Generated file contracts (DES-010, DES-011,
DES-012)".  Every insertion of spec text goes through ``encoders``; names come
from ``naming``.  Each file is UTF-8, LF, with exactly one trailing newline.
"""

from __future__ import annotations

from pycli_scaffold import encoders, naming
from pycli_scaffold.model import Argument, Command, Missing, Spec


def _file(lines: list[str]) -> bytes:
    return ("\n".join(lines) + "\n").encode("utf-8")


def _literal(argument: Argument) -> str:
    return encoders.py_default(argument.type_name, argument.default)


def _is_optional(argument: Argument) -> bool:
    return argument.type_name != "bool" and not argument.required and argument.default is Missing


def _model_field(argument: Argument) -> str:
    """One dataclass field (REQ-037 field rules)."""
    if argument.type_name == "bool":
        return f"{argument.name}: bool = False"
    if argument.required:
        return f"{argument.name}: {argument.type_name}"
    if argument.default is Missing:
        return f"{argument.name}: {argument.type_name} | None = None"
    return f"{argument.name}: {argument.type_name} = {_literal(argument)}"


def _option_param(argument: Argument) -> str:
    """One Typer parameter with its ``typer.Option`` default."""
    flag = f'"--{naming.cli_name(argument.name)}"'
    help_text = f"help={encoders.py_str(argument.description)}"
    if argument.type_name == "bool":
        annotation, default = "bool", "False"
    elif argument.required:
        annotation, default = argument.type_name, "..."
    elif argument.default is Missing:
        annotation, default = f"{argument.type_name} | None", "None"
    else:
        annotation, default = argument.type_name, _literal(argument)
    return f"{argument.name}: {annotation} = typer.Option({default}, {flag}, {help_text})"


def _model_block(command: Command) -> list[str]:
    lines = ["@dataclass(frozen=True, kw_only=True)", f"class {naming.class_name(command.name)}:"]
    if command.arguments:
        lines.extend(f"    {_model_field(argument)}" for argument in command.arguments)
    else:
        lines.append("    pass")
    return lines


def _command_block(command: Command) -> list[str]:
    function = command.name
    class_ = naming.class_name(command.name)
    cli = naming.cli_name(command.name)
    lines = [f"@app.command(name={encoders.py_str(cli)}, help={encoders.py_str(command.description)})"]
    if command.arguments:
        lines.append(f"def {function}(")
        lines.extend(f"    {_option_param(argument)}," for argument in command.arguments)
        lines.append(") -> None:")
    else:
        lines.append(f"def {function}() -> None:")
    keywords = ", ".join(f"{argument.name}={argument.name}" for argument in command.arguments)
    lines.append(f"    handlers.{function}(models.{class_}({keywords}))")
    return lines


def _join_blocks(blocks: list[list[str]]) -> list[str]:
    """Join top-level blocks with two blank lines between them."""
    lines: list[str] = []
    for index, block in enumerate(blocks):
        if index:
            lines.extend(["", ""])
        lines.extend(block)
    return lines


def render_pyproject(spec: Spec) -> bytes:
    folder = naming.derive_tool(spec.tool.name).folder
    package = naming.derive_tool(spec.tool.name).package
    lines = [
        "[project]",
        f"name = {encoders.toml_str(folder)}",
        'version = "0.1.0"',
        f"description = {encoders.toml_str(encoders.one_line(spec.tool.description))}",
        'readme = "README.md"',
        'requires-python = ">=3.10"',
        'dependencies = ["typer>=0.29.1,<0.30"]',
        "",
        "[project.scripts]",
        f'{folder} = "{package}.cli:app"',
        "",
        "[dependency-groups]",
        'dev = ["pytest>=9.2,<10"]',
        "",
        "[build-system]",
        'requires = ["uv_build>=0.13.8,<0.14"]',
        'build-backend = "uv_build"',
    ]
    return _file(lines)


def render_init(spec: Spec) -> bytes:
    return b""


def render_main(spec: Spec) -> bytes:
    tool = naming.derive_tool(spec.tool.name)
    lines = [
        f"from {tool.package}.cli import app",
        "",
        "",
        'if __name__ == "__main__":',
        f"    app(prog_name={encoders.py_str(tool.folder)})",
    ]
    return _file(lines)


def render_cli(spec: Spec) -> bytes:
    tool = naming.derive_tool(spec.tool.name)
    header = [
        "import typer",
        "",
        f"from {tool.package} import handlers, models",
        "",
        f"app = typer.Typer(help={encoders.py_str(spec.tool.description)}, "
        "rich_markup_mode=None, add_completion=False)",
    ]
    callback = ["@app.callback()", "def main() -> None:", "    pass"]
    blocks = [callback] + [_command_block(command) for command in spec.commands]
    lines = header + ["", ""] + _join_blocks(blocks)
    return _file(lines)


def render_models(spec: Spec) -> bytes:
    blocks = [_model_block(command) for command in spec.commands]
    lines = ["from dataclasses import dataclass", "", ""] + _join_blocks(blocks)
    return _file(lines)


def render_handlers(spec: Spec) -> bytes:
    tool = naming.derive_tool(spec.tool.name)
    classes = [naming.class_name(command.name) for command in spec.commands]
    blocks = [
        [
            f"def {command.name}(args: {naming.class_name(command.name)}) -> None:",
            "    raise NotImplementedError",
        ]
        for command in spec.commands
    ]
    lines = [f"from {tool.package}.models import {', '.join(classes)}", "", ""]
    lines += _join_blocks(blocks)
    return _file(lines)


def render_test_cli(spec: Spec) -> bytes:
    tool = naming.derive_tool(spec.tool.name)
    header = [
        "import pytest",
        "from typer.testing import CliRunner",
        "",
        f"from {tool.package}.cli import app",
        "",
        "runner = CliRunner()",
    ]
    blocks = []
    for command in spec.commands:
        cli = naming.cli_name(command.name)
        blocks.append(
            [
                '@pytest.mark.skip(reason="not implemented")',
                f"def test_{command.name}() -> None:",
                f"    result = runner.invoke(app, [{encoders.py_str(cli)}, \"--help\"])",
                "    assert result.exit_code == 0",
            ]
        )
    lines = header + ["", ""] + _join_blocks(blocks)
    return _file(lines)


def render_project_files(spec: Spec) -> tuple[tuple[str, bytes], ...]:
    """The seven files other than README.md, in fixed order (paths relative to the project)."""
    package = naming.derive_tool(spec.tool.name).package
    return (
        ("pyproject.toml", render_pyproject(spec)),
        (f"src/{package}/__init__.py", render_init(spec)),
        (f"src/{package}/__main__.py", render_main(spec)),
        (f"src/{package}/cli.py", render_cli(spec)),
        (f"src/{package}/models.py", render_models(spec)),
        (f"src/{package}/handlers.py", render_handlers(spec)),
        ("tests/test_cli.py", render_test_cli(spec)),
    )
