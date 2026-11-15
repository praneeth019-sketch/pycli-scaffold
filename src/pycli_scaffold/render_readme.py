"""Generated README renderer (T-010, DES-011).

Section order is fixed: title and description, ``## Setup``, ``## Usage``
(one ``###`` per command in spec order), ``## Development``.  Spec text in
prose and table cells goes through the Markdown encoders; names used in code
fences and headings are grammar-restricted and need no escaping.
"""

from __future__ import annotations

from pycli_scaffold import encoders, naming
from pycli_scaffold.model import Argument, Command, Missing, Spec


def _type_column(argument: Argument) -> str:
    return "flag" if argument.type_name == "bool" else argument.type_name


def _required_column(argument: Argument) -> str:
    return "yes" if argument.required else "no"


def _default_column(argument: Argument) -> str:
    if argument.type_name == "bool":
        return "false"
    if argument.default is Missing:
        return ""
    return encoders.md_text(encoders.py_default(argument.type_name, argument.default))


def _usage_part(argument: Argument) -> str:
    option = f"--{naming.cli_name(argument.name)}"
    if argument.type_name == "bool":
        part = option
    else:
        part = f"{option} <{argument.type_name}>"
    if argument.required:
        return part
    return f"[{part}]"


def _command_section(tool_folder: str, command: Command) -> list[str]:
    cli = naming.cli_name(command.name)
    lines = [f"### {cli}", "", encoders.md_text(encoders.one_line(command.description)), ""]
    usage = " ".join([tool_folder, cli] + [_usage_part(a) for a in command.arguments])
    lines += ["```text", usage, "```", ""]
    if not command.arguments:
        lines += ["This command has no options.", ""]
        return lines
    lines += [
        "| Option | Type | Required | Default | Description |",
        "| --- | --- | --- | --- | --- |",
    ]
    for argument in command.arguments:
        option = encoders.md_cell(f"--{naming.cli_name(argument.name)}")
        description = encoders.md_cell(argument.description)
        lines.append(
            f"| {option} | {_type_column(argument)} | {_required_column(argument)} "
            f"| {_default_column(argument)} | {description} |"
        )
    lines.append("")
    return lines


def render_readme(spec: Spec) -> bytes:
    """Return the generated README.md bytes (UTF-8, LF, one trailing newline)."""
    tool = naming.derive_tool(spec.tool.name)
    lines = [
        f"# {tool.folder}",
        "",
        encoders.md_text(encoders.one_line(spec.tool.description)),
        "",
        "## Setup",
        "",
        "```bash",
        "uv sync",
        "```",
        "",
        "## Usage",
        "",
        "Show the help for all commands:",
        "",
        "```bash",
        f"uv run {tool.folder} --help",
        "```",
        "",
    ]
    for command in spec.commands:
        lines += _command_section(tool.folder, command)
    lines += [
        "## Development",
        "",
        f"Implement each command in `src/{tool.package}/handlers.py`, then run:",
        "",
        "```bash",
        "uv run pytest",
        "```",
        "",
    ]
    text = "\n".join(lines)
    return (text.rstrip("\n") + "\n").encode("utf-8")
