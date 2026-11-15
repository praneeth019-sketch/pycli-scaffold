"""Tests for validator.py (T-008). Library level: loader, then validator, on YAML text."""

from pathlib import Path

import pytest

from pycli_scaffold import loader, validator
from pycli_scaffold.model import Missing, Spec

FIXTURES = Path(__file__).parent / "fixtures" / "specs"

HEADER = "tool:\n  name: filetool\n  description: A tool.\n"


def _check(tmp_path, text, name="spec.yaml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    result = loader.load(path)
    assert result.tree is not None or result.yaml_errors
    if result.yaml_errors:
        return result.yaml_errors
    return validator.validate(result.tree, result.tagged_nodes)


def _ok(tmp_path, text):
    result = _check(tmp_path, text)
    assert isinstance(result, Spec), result
    return result


def _errors(tmp_path, text):
    result = _check(tmp_path, text)
    assert isinstance(result, list) and result, result
    return result


def _one(tmp_path, text):
    errors = _errors(tmp_path, text)
    assert len(errors) == 1, errors
    return errors[0]


def _cmd(args: str = "", command_name: str = "run") -> str:
    body = f"commands:\n  - name: {command_name}\n    description: Run it.\n"
    if args:
        body += "    arguments:\n" + args
    return HEADER + body


def _arg(name="x", type_="str", extra="", description="Desc."):
    # Non-bool arguments need `required`; add it unless the test supplies it.
    if type_ != "bool" and "required" not in extra:
        extra = "        required: true\n" + extra
    return (
        f"      - name: {name}\n"
        f"        type: {type_}\n"
        f"        description: {description}\n"
        f"{extra}"
    )


# --- fixtures and supported types -------------------------------------------

def test_supported_types_constant():
    assert validator.SUPPORTED_TYPES == ("str", "int", "float", "bool")


@pytest.mark.parametrize("fixture", ["filetool.yaml", "oneshot.yaml", "all_shapes.yaml"])
def test_fixture_specs_validate(tmp_path, fixture):
    result = loader.load(FIXTURES / fixture)
    spec = validator.validate(result.tree, result.tagged_nodes)
    assert isinstance(spec, Spec)


def test_oneshot_arguments_omitted_equals_empty(tmp_path):
    spec = _ok(tmp_path, HEADER + "commands:\n  - name: run_once\n    description: Once.\n")
    assert spec.commands[0].arguments == ()


def test_copy_all_empty_arguments_equals_omitted(tmp_path):
    omitted = _ok(tmp_path, HEADER + "commands:\n  - name: a\n    description: d\n").commands[0]
    empty = _ok(tmp_path, HEADER + "commands:\n  - name: a\n    description: d\n    arguments: []\n").commands[0]
    assert omitted.arguments == empty.arguments == ()


# --- root, tool and commands ----------------------------------------------

def test_missing_tool_and_commands(tmp_path):
    errors = _errors(tmp_path, "other: 1\n")
    messages = [(e.location, e.message) for e in errors]
    assert ("<root>", "unknown key") not in messages
    assert ("other", "unknown key") in messages
    assert ("<root>", "missing required key 'tool'") in messages
    assert ("<root>", "missing required key 'commands'") in messages


def test_empty_commands_is_error(tmp_path):
    error = _one(tmp_path, HEADER + "commands: []\n")
    assert error.location == "commands"
    assert error.message == "commands must contain at least one command"


def test_commands_null_is_type_error(tmp_path):
    error = _one(tmp_path, HEADER + "commands:\n")
    assert error.location == "commands"
    assert error.message == "must be a sequence (got null)"


def test_tool_description_empty_accepted(tmp_path):
    text = "tool:\n  name: filetool\n  description: ''\ncommands:\n  - name: run\n    description: ''\n"
    spec = _ok(tmp_path, text)
    assert spec.tool.description == ""


def test_description_must_be_string(tmp_path):
    error = _one(tmp_path, "tool:\n  name: filetool\n  description: 5\ncommands:\n  - name: run\n    description: d\n")
    assert error.location == "tool.description"
    assert error.message == "must be a string (got int)"


def test_name_null_is_type_error(tmp_path):
    error = _one(tmp_path, "tool:\n  name: null\n  description: d\ncommands:\n  - name: run\n    description: d\n")
    assert error.location == "tool.name"
    assert error.message == "must be a string (got null)"


# --- names (AC-011, AC-012, AC-036) -----------------------------------------

@pytest.mark.parametrize("bad", ["dry-run", "DryRun", "1abc", "_x", "x_", "a__b"])
def test_bad_grammar_names(tmp_path, bad):
    error = _one(tmp_path, _cmd(command_name=bad))
    assert error.location == "commands[0].name"
    assert "name grammar" in error.message


@pytest.mark.parametrize("reserved", ["import", "help", "self", "main", "cli", "str", "int"])
def test_reserved_command_names(tmp_path, reserved):
    error = _one(tmp_path, _cmd(command_name=reserved))
    assert error.location == "commands[0].name"


@pytest.mark.parametrize("ok", ["list", "match", "case", "type", "sys", "pytest", "dry_run"])
def test_accepted_command_names(tmp_path, ok):
    spec = _ok(tmp_path, _cmd(command_name=ok))
    assert spec.commands[0].name == ok


@pytest.mark.parametrize("name", ["json", "email", "distutils", "tomllib"])
def test_stdlib_shadow_tool_names(tmp_path, name):
    text = f"tool:\n  name: {name}\n  description: d\ncommands:\n  - name: run\n    description: d\n"
    error = _one(tmp_path, text)
    assert error.location == "tool.name"
    assert "standard-library" in error.message


@pytest.mark.parametrize("name", ["pydantic", "rich", "pytest"])
def test_dependency_shadow_tool_names(tmp_path, name):
    text = f"tool:\n  name: {name}\n  description: d\ncommands:\n  - name: run\n    description: d\n"
    error = _one(tmp_path, text)
    assert "imported by the generated project's dependencies" in error.message


def test_builtin_type_name_accepted_as_tool(tmp_path):
    text = "tool:\n  name: str\n  description: d\ncommands:\n  - name: run\n    description: d\n"
    assert isinstance(_ok(tmp_path, text), Spec)


def test_argument_reserved_name_rejected(tmp_path):
    error = _one(tmp_path, _cmd(_arg(name="int")))
    assert error.location == "commands[0].arguments[0].name"


# --- duplicates (REQ-014) ----------------------------------------------------

def test_duplicate_command_name(tmp_path):
    text = HEADER + (
        "commands:\n"
        "  - name: run\n    description: a\n"
        "  - name: run\n    description: b\n"
    )
    error = _one(tmp_path, text)
    assert error.location == "commands[1]"
    assert "commands[0]" in error.message


def test_class_name_collision(tmp_path):
    text = HEADER + (
        "commands:\n"
        "  - name: a_1\n    description: a\n"
        "  - name: a1\n    description: b\n"
    )
    error = _one(tmp_path, text)
    assert error.location == "commands[1]"
    assert "A1Input" in error.message and "commands[0]" in error.message


def test_duplicate_argument_name(tmp_path):
    error = _one(tmp_path, _cmd(_arg("a") + _arg("a")))
    assert error.location == "commands[0].arguments[1]"
    assert "arguments[0]" in error.message


def test_argument_names_a_1_and_a1_distinct(tmp_path):
    spec = _ok(tmp_path, _cmd(_arg("a_1") + _arg("a1")))
    assert [a.name for a in spec.commands[0].arguments] == ["a_1", "a1"]


# --- arguments: type and required (AC-006..009, AC-013) ---------------------

def test_bool_argument_only_name_type_description(tmp_path):
    spec = _ok(tmp_path, _cmd(_arg("verbose", "bool")))
    arg = spec.commands[0].arguments[0]
    assert arg.type_name == "bool"
    assert arg.required is False
    assert arg.default is Missing


@pytest.mark.parametrize("extra", ["        required: false\n", "        default: true\n"])
def test_bool_with_required_or_default_rejected(tmp_path, extra):
    error = _one(tmp_path, _cmd(_arg("verbose", "bool", extra)))
    assert error.location.startswith("commands[0].arguments[0].")


def test_invalid_type(tmp_path):
    error = _one(tmp_path, _cmd(_arg("x", "list")))
    assert error.location == "commands[0].arguments[0].type"
    assert error.message == "must be one of str, int, float, bool (got 'list')"


def test_invalid_type_skips_type_dependent_required_presence(tmp_path):
    errors = _errors(tmp_path, _cmd(_arg("x", "list")))
    assert all("required" not in e.message for e in errors)


def test_missing_required_for_non_bool(tmp_path):
    error = _one(tmp_path, _cmd("      - name: x\n        type: str\n        description: Desc.\n"))
    assert error.location == "commands[0].arguments[0]"
    assert error.message == "missing required key 'required'"


@pytest.mark.parametrize("value, got", [("yes", "str"), ("1", "int"), ('"true"', "str")])
def test_required_must_be_yaml_bool(tmp_path, value, got):
    error = _one(tmp_path, _cmd(_arg("x", "str", f"        required: {value}\n")))
    assert error.location == "commands[0].arguments[0].required"
    assert error.message == f"must be a YAML bool (got {got})"


def test_default_on_required_rejected(tmp_path):
    error = _one(tmp_path, _cmd(_arg("x", "str", "        required: true\n        default: a\n")))
    assert error.location == "commands[0].arguments[0].default"


def test_default_str_yes_accepted(tmp_path):
    spec = _ok(tmp_path, _cmd(_arg("x", "str", "        required: false\n        default: yes\n")))
    assert spec.commands[0].arguments[0].default == "yes"


def test_default_wrong_type(tmp_path):
    error = _one(tmp_path, _cmd(_arg("x", "int", "        required: false\n        default: '3'\n")))
    assert error.location == "commands[0].arguments[0].default"
    assert "must be an integer" in error.message


def test_float_default_from_int_converts(tmp_path):
    spec = _ok(tmp_path, _cmd(_arg("x", "float", "        required: false\n        default: 2\n")))
    assert spec.commands[0].arguments[0].default == 2.0
    assert isinstance(spec.commands[0].arguments[0].default, float)


@pytest.mark.parametrize("value", ["9007199254740993", "1e999", ".inf", "-.inf", ".nan", "true"])
def test_float_default_rejects(tmp_path, value):
    error = _one(tmp_path, _cmd(_arg("x", "float", f"        required: false\n        default: {value}\n")))
    assert error.location == "commands[0].arguments[0].default"


def test_float_default_2_53_and_1e300_accepted(tmp_path):
    spec = _ok(
        tmp_path,
        _cmd(
            _arg("a", "float", "        required: false\n        default: 9007199254740992\n")
            + _arg("b", "float", "        required: false\n        default: 1e300\n")
        ),
    )
    assert spec.commands[0].arguments[0].default == 9007199254740992.0
    assert spec.commands[0].arguments[1].default == 1e300


def test_int_default_bool_rejected(tmp_path):
    error = _one(tmp_path, _cmd(_arg("x", "int", "        required: false\n        default: true\n")))
    assert "must be an integer" in error.message


# --- unknown keys and missing keys -------------------------------------------

def test_unknown_argument_key(tmp_path):
    error = _one(tmp_path, _cmd(_arg("x", "str", "        required: true\n        color: red\n")))
    assert error.location == "commands[0].arguments[0].color"
    assert error.message == "unknown key"


def test_missing_argument_description(tmp_path):
    text = _cmd(
        "      - name: x\n        type: str\n        required: true\n"
    )
    error = _one(tmp_path, text)
    assert error.location == "commands[0].arguments[0]"
    assert error.message == "missing required key 'description'"


def test_empty_argument_description_accepted(tmp_path):
    spec = _ok(tmp_path, _cmd(_arg("x", "str", "        required: true\n", description="''")))
    assert spec.commands[0].arguments[0].description == ""


def test_argument_name_must_not_be_null(tmp_path):
    text = _cmd("      - name: null\n        type: str\n        description: d\n        required: true\n")
    error = _one(tmp_path, text)
    assert error.location == "commands[0].arguments[0].name"


# --- large ints and the digit cap (REQ-009) ---------------------------------

def test_cap_error_for_default_location(tmp_path):
    big = "1" * 4301
    error = _one(tmp_path, _cmd(_arg("x", "int", f"        required: false\n        default: {big}\n")))
    assert error.location == "commands[0].arguments[0].default"
    assert error.message == "integer has 4301 digits; at most 4300 are supported"


def test_cap_error_for_required_value_not_crash(tmp_path):
    big = "1" * 4301
    error = _one(tmp_path, _cmd(_arg("x", "str", f"        required: {big}\n")))
    assert error.message == "integer has 4301 digits; at most 4300 are supported"


def test_cap_error_for_name_not_crash(tmp_path):
    big = "1" * 4301
    text = f"tool:\n  name: {big}\n  description: d\ncommands:\n  - name: run\n    description: d\n"
    error = _one(tmp_path, text)
    assert "4301 digits" in error.message


# --- REQ-039 string rules ----------------------------------------------------

def test_surrogate_in_description_rejected(tmp_path):
    text = 'tool:\n  name: filetool\n  description: "a\\uD800b"\ncommands:\n  - name: run\n    description: d\n'
    error = _one(tmp_path, text)
    assert error.location == "tool.description"
    assert "surrogate" in error.message


@pytest.mark.parametrize("escape", ["\\f", "\\r", "\\e", "\\x7F"])
def test_control_character_in_description_rejected(tmp_path, escape):
    text = f'tool:\n  name: filetool\n  description: "a{escape}b"\ncommands:\n  - name: run\n    description: d\n'
    error = _one(tmp_path, text)
    assert "control character" in error.message


def test_tab_and_newline_in_description_accepted(tmp_path):
    text = 'tool:\n  name: filetool\n  description: "a\\tb\\nc"\ncommands:\n  - name: run\n    description: d\n'
    assert isinstance(_ok(tmp_path, text), Spec)


def test_control_character_in_string_default_rejected(tmp_path):
    error = _one(tmp_path, _cmd(_arg("x", "str", '        required: false\n        default: "a\\rb"\n')))
    assert "control character" in error.message


# --- structure and location --------------------------------------------------

def test_location_index_path(tmp_path):
    text = _cmd(_arg("a", "str", "        required: true\n") + _arg("b", "str", "        required: true\n") + _arg("c", "int", "        required: yes\n"))
    error = _one(tmp_path, text)
    assert error.location == "commands[0].arguments[2].required"


def test_collect_all_errors_in_traversal_order(tmp_path):
    text = (
        "tool:\n  name: 'bad-name'\n  description: 5\n"
        "commands: []\n"
    )
    errors = _errors(tmp_path, text)
    locations = [e.location for e in errors]
    assert locations == ["tool.name", "tool.description", "commands"]


def test_invalid_spec_returns_no_spec(tmp_path):
    result = _check(tmp_path, HEADER + "commands: []\n")
    assert not isinstance(result, Spec)
    assert isinstance(result, list)


def test_tagged_node_skipped_and_reported_by_loader(tmp_path):
    path = tmp_path / "spec.yaml"
    path.write_text("tool:\n  name: filetool\n  description: !!str d\ncommands:\n  - name: run\n    description: d\n", encoding="utf-8")
    result = loader.load(path)
    assert any("explicit YAML tags" in e.message for e in result.yaml_errors)
    assert validator.validate(result.tree, result.tagged_nodes) == []


def test_none_tree_reports_error():
    errors = validator.validate(None)
    assert len(errors) == 1
