"""Spec rules through the real console script (T-016).

Each invalid spec must exit 1 (or 2 for usage), print its located error, and
leave the target folder absent.  Specs are written inline.
"""

import re
from pathlib import Path

import pytest

from support import scaffold, scaffold_args, write_spec

BASE_TOOL = "tool:\n  name: filetool\n  description: A tool.\n"


def _command(args: str = "", name: str = "run", description: str = "Run it.") -> str:
    text = f"  - name: {name}\n    description: {description}\n"
    if args:
        text += "    arguments:\n" + args
    return text


def _spec(commands: str, tool: str = BASE_TOOL) -> str:
    return tool + "commands:\n" + commands


def _arg(name="x", type_="str", extra="", description="Desc.") -> str:
    return (
        f"      - name: {name}\n"
        f"        type: {type_}\n"
        f"        description: {description}\n"
        f"{extra}"
    )


REQ = "        required: true\n"
OPT = "        required: false\n"


# (id, spec text, expected location or None, expected message fragment, target folder)
INVALID = [
    ("missing-tool", "commands:\n" + _command(), "<root>", "missing required key 'tool'", "filetool"),
    ("missing-commands", BASE_TOOL, "<root>", "missing required key 'commands'", "filetool"),
    ("unknown-root-key", _spec(_command()) + "extra: 1\n", "extra", "unknown key", "filetool"),
    ("empty-commands", BASE_TOOL + "commands: []\n", "commands", "commands must contain at least one command", "filetool"),
    ("tool-description-int", "tool:\n  name: filetool\n  description: 5\ncommands:\n" + _command(), "tool.description", "must be a string (got int)", "filetool"),
    ("command-missing-description", BASE_TOOL + "commands:\n  - name: run\n", "commands[0]", "missing required key 'description'", "filetool"),
    ("command-dash-name", _spec(_command(name="dry-run")), "commands[0].name", "does not match the required name grammar", "filetool"),
    ("command-keyword-name", _spec(_command(name="import")), "commands[0].name", "reserved keyword or identifier", "filetool"),
    ("command-type-name", _spec(_command(name="str")), "commands[0].name", "reserved type name", "filetool"),
    ("tool-stdlib-shadow", "tool:\n  name: json\n  description: d\ncommands:\n" + _command(), "tool.name", "standard-library module name", "json"),
    ("tool-dependency-shadow", "tool:\n  name: rich\n  description: d\ncommands:\n" + _command(), "tool.name", "imported by the generated project's dependencies (rich)", "rich"),
    ("duplicate-command", _spec(_command() + _command()), "commands[1]", "duplicate command name 'run' (same as commands[0])", "filetool"),
    ("class-name-collision", _spec(_command(name="a_1") + _command(name="a1")), "commands[1]", "command class name 'A1Input' collides with commands[0]", "filetool"),
    ("bool-with-required", _spec(_command(_arg("v", "bool", OPT))), "commands[0].arguments[0].required", "bool arguments cannot have 'required'", "filetool"),
    ("bool-with-default", _spec(_command(_arg("v", "bool", "        default: true\n"))), "commands[0].arguments[0].default", "bool arguments cannot have a default", "filetool"),
    ("invalid-type", _spec(_command(_arg("x", "list", REQ))), "commands[0].arguments[0].type", "must be one of str, int, float, bool (got 'list')", "filetool"),
    ("required-yes", _spec(_command(_arg("x", "str", "        required: yes\n"))), "commands[0].arguments[0].required", "must be a YAML bool (got str)", "filetool"),
    ("required-one", _spec(_command(_arg("x", "str", "        required: 1\n"))), "commands[0].arguments[0].required", "must be a YAML bool (got int)", "filetool"),
    ("default-on-required", _spec(_command(_arg("x", "str", REQ + "        default: a\n"))), "commands[0].arguments[0].default", "default is allowed only when 'required' is false", "filetool"),
    ("int-default-bool", _spec(_command(_arg("x", "int", OPT + "        default: true\n"))), "commands[0].arguments[0].default", "default for an int argument must be an integer; got bool", "filetool"),
    ("float-default-above-2-53", _spec(_command(_arg("x", "float", OPT + "        default: 9007199254740993\n"))), "commands[0].arguments[0].default", "larger than 2**53", "filetool"),
    ("float-default-inf", _spec(_command(_arg("x", "float", OPT + "        default: .inf\n"))), "commands[0].arguments[0].default", "float default must be finite", "filetool"),
    ("float-default-1e999", _spec(_command(_arg("x", "float", OPT + "        default: 1e999\n"))), "commands[0].arguments[0].default", "the literal is out of range", "filetool"),
    ("float-default-bool", _spec(_command(_arg("x", "float", OPT + "        default: true\n"))), "commands[0].arguments[0].default", "default for a float argument must be a number; got bool", "filetool"),
    ("digits-4301", _spec(_command(_arg("x", "int", OPT + f"        default: {'1' * 4301}\n"))), "commands[0].arguments[0].default", "integer has 4301 digits; at most 4300 are supported", "filetool"),
    ("surrogate-description", 'tool:\n  name: filetool\n  description: "a\\uD800b"\ncommands:\n' + _command(), "tool.description", "surrogate code point", "filetool"),
    ("form-feed-description", 'tool:\n  name: filetool\n  description: "a\\fb"\ncommands:\n' + _command(), "tool.description", "control character (U+000C)", "filetool"),
    ("escape-description", 'tool:\n  name: filetool\n  description: "a\\eb"\ncommands:\n' + _command(), "tool.description", "control character (U+001B)", "filetool"),
    ("cr-description", 'tool:\n  name: filetool\n  description: "a\\rb"\ncommands:\n' + _command(), "tool.description", "control character (U+000D)", "filetool"),
    ("del-description", 'tool:\n  name: filetool\n  description: "a\\x7Fb"\ncommands:\n' + _command(), "tool.description", "control character (U+007F)", "filetool"),
    ("c1-description", 'tool:\n  name: filetool\n  description: "a\\x85b"\ncommands:\n' + _command(), "tool.description", "control character (U+0085)", "filetool"),
    ("control-in-string-default", _spec(_command(_arg("x", "str", OPT + '        default: "a\\rb"\n'))), "commands[0].arguments[0].default", "control character (U+000D)", "filetool"),
    ("duplicate-key", "tool:\n  name: filetool\n  name: other\n  description: d\ncommands:\n" + _command(), "tool.name", "duplicate key 'name'", "filetool"),
    ("unknown-argument-key", _spec(_command(_arg("x", "str", REQ + "        color: red\n"))), "commands[0].arguments[0].color", "unknown key", "filetool"),
    ("argument-missing-description", _spec(_command("      - name: x\n        type: str\n" + REQ)), "commands[0].arguments[0]", "missing required key 'description'", "filetool"),
    ("duplicate-argument", _spec(_command(_arg("a", "str", REQ) + _arg("a", "str", REQ))), "commands[0].arguments[1]", "duplicate argument name 'a' (same as arguments[0])", "filetool"),
    ("alias", "a: &x 1\nb: *x\n", None, "aliases are not supported", "filetool"),
    ("anchor", "a: &x 1\nb: 2\n", None, "anchors are not supported", "filetool"),
    ("explicit-tag", BASE_TOOL + "commands: !!seq []\n", None, "explicit YAML tags are not supported", "filetool"),
    ("two-documents", _spec(_command()) + "---\nother: 1\n", None, "multiple YAML documents are not allowed", "filetool"),
    ("empty-file", "", None, "empty file", "filetool"),
    ("comment-only", "# nothing here\n", None, "empty file", "filetool"),
    ("invalid-yaml", "tool: [1, 2\n", None, "invalid YAML at line", "filetool"),
]


@pytest.mark.parametrize("case", INVALID, ids=[c[0] for c in INVALID])
def test_invalid_spec_reports_located_error_and_writes_nothing(tmp_path, case):
    _, text, location, message, folder = case
    spec = write_spec(tmp_path, text)
    result = scaffold(Path(spec.name), tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    lines = result.stderr.strip().splitlines()
    expected_prefix = f"spec.yaml: {location}: " if location is not None else "spec.yaml: "
    assert any(line.startswith(expected_prefix) and message in line for line in lines), result.stderr
    assert re.search(r"^\d+ error\(s\); nothing written\.$", lines[-1]), lines[-1]
    assert not (tmp_path / folder).exists()


def test_non_utf8_file_is_one_error(tmp_path):
    spec = tmp_path / "spec.yaml"
    spec.write_bytes(b"tool: \xff\n")
    result = scaffold(Path(spec.name), tmp_path)
    assert result.returncode == 1
    assert "spec.yaml: not valid UTF-8 (byte offset 6)" in result.stderr
    assert not (tmp_path / "filetool").exists()


def test_missing_spec_path_exits_one(tmp_path):
    result = scaffold(tmp_path / "missing.yaml", tmp_path)
    assert result.returncode == 1
    assert "cannot read file:" in result.stderr


def test_several_errors_reported_in_one_run(tmp_path):
    spec = write_spec(
        tmp_path,
        _spec(_command(_arg("a", "list", REQ) + _arg("b", "int", "        required: yes\n"))),
    )
    result = scaffold(Path(spec.name), tmp_path)
    assert result.returncode == 1
    lines = result.stderr.strip().splitlines()
    assert lines[-1] == "2 error(s); nothing written."
    assert any("arguments[0].type" in line for line in lines)
    assert any("arguments[1].required" in line for line in lines)


# --- accepted names (AC-036 at CLI level) ----------------------------------

@pytest.mark.parametrize("name", ["sys", "pytest"])
def test_dependency_and_stdlib_names_accepted_as_command_and_argument(tmp_path, name):
    spec = write_spec(tmp_path, _spec(_command(_arg(name, "str", REQ), name=name)))
    result = scaffold(Path(spec.name), tmp_path)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "filetool").is_dir()


def test_builtin_type_name_accepted_as_tool(tmp_path):
    text = "tool:\n  name: str\n  description: d\ncommands:\n" + _command()
    spec = write_spec(tmp_path, text)
    result = scaffold(Path(spec.name), tmp_path)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "str").is_dir()


def test_list_command_name_accepted(tmp_path):
    spec = write_spec(tmp_path, _spec(_command(name="list")))
    assert scaffold(Path(spec.name), tmp_path).returncode == 0
    assert (tmp_path / "filetool").is_dir()


# --- usage and missing-spec behaviour (AC-035) -------------------------------

def test_no_arguments_exits_two(tmp_path):
    result = scaffold_args([], tmp_path)
    assert result.returncode == 2
    assert list(tmp_path.iterdir()) == []


def test_readme_with_spec_exits_two(tmp_path):
    spec = write_spec(tmp_path, _spec(_command()))
    result = scaffold_args(["--readme", str(spec)], tmp_path)
    assert result.returncode == 2


def test_missing_spec_with_existing_folder_exits_one(tmp_path):
    (tmp_path / "filetool").mkdir()
    result = scaffold(tmp_path / "missing.yaml", tmp_path)
    assert result.returncode == 1
    assert "already exists" not in result.stderr
