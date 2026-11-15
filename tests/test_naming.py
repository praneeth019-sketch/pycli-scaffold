import keyword
import re
import sys

import pytest

from pycli_scaffold import naming


# ---------------------------------------------------------------------------
# AC-011 grammar rejection / acceptance
# ---------------------------------------------------------------------------

REJECTED_GRAMMAR = ["dry-run", "DryRun", "1abc", "_x", "x_", "a__b"]


@pytest.mark.parametrize("name", REJECTED_GRAMMAR)
@pytest.mark.parametrize("kind", ["tool", "command", "argument"])
def test_grammar_rejected(name, kind):
    reason = naming.check_name(name, kind)
    assert reason is not None
    assert "grammar" in reason


def test_dry_run_accepted():
    assert naming.check_name("dry_run", "tool") is None


# ---------------------------------------------------------------------------
# Set A: every entry rejected everywhere
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(naming.RESERVED_KEYWORDS_AND_IDENTIFIERS))
@pytest.mark.parametrize("kind", ["tool", "command", "argument"])
def test_set_a_rejected_everywhere(name, kind):
    reason = naming.check_name(name, kind)
    assert reason is not None
    assert name in reason


# ---------------------------------------------------------------------------
# Set B: reserved type names
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["str", "int", "float", "bool"])
@pytest.mark.parametrize("kind", ["command", "argument"])
def test_type_names_rejected_as_command_and_argument(name, kind):
    reason = naming.check_name(name, kind)
    assert reason is not None
    assert name in reason


@pytest.mark.parametrize("name", ["str", "int", "float", "bool"])
def test_type_names_accepted_as_tool(name):
    assert naming.check_name(name, "tool") is None


def test_list_accepted():
    assert naming.check_name("list", "tool") is None
    assert naming.check_name("list", "command") is None
    assert naming.check_name("list", "argument") is None


# ---------------------------------------------------------------------------
# Soft keywords remain usable
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["match", "case", "type"])
@pytest.mark.parametrize("kind", ["tool", "command", "argument"])
def test_soft_keywords_accepted(name, kind):
    assert naming.check_name(name, kind) is None


# ---------------------------------------------------------------------------
# Shadow sets (tool only)
# ---------------------------------------------------------------------------

STDLIB_SHADOW_EXAMPLES = ["json", "email", "distutils", "tomllib"]
DEPENDENCY_SHADOW_EXAMPLES = ["pydantic", "rich", "pytest"]


@pytest.mark.parametrize("name", STDLIB_SHADOW_EXAMPLES)
def test_stdlib_shadow_rejected_for_tool(name):
    reason = naming.check_name(name, "tool")
    assert reason is not None
    assert "standard-library" in reason
    assert name in reason


@pytest.mark.parametrize("name", DEPENDENCY_SHADOW_EXAMPLES)
def test_dependency_shadow_rejected_for_tool(name):
    reason = naming.check_name(name, "tool")
    assert reason is not None
    assert "dependencies" in reason
    assert f"({name})" in reason


@pytest.mark.parametrize("name", ["sys", "pytest"])
def test_shadow_names_accepted_as_command_and_argument(name):
    assert naming.check_name(name, "command") is None
    assert naming.check_name(name, "argument") is None


# ---------------------------------------------------------------------------
# Derivations
# ---------------------------------------------------------------------------


def test_class_name_simple():
    assert naming.class_name("run") == "RunInput"


@pytest.mark.parametrize("name", ["a_1", "a1"])
def test_class_name_a1(name):
    assert naming.class_name(name) == "A1Input"


def test_class_name_multi_segment():
    assert naming.class_name("dry_run_fast") == "DryRunFastInput"


def test_cli_name():
    assert naming.cli_name("my_tool") == "my-tool"
    assert naming.cli_name("plain") == "plain"


def test_derive_tool():
    names = naming.derive_tool("my_tool")
    assert names.folder == "my-tool"
    assert names.script == "my-tool"
    assert names.package == "my_tool"


def test_derive_tool_single_word():
    names = naming.derive_tool("tool")
    assert (names.folder, names.script, names.package) == ("tool", "tool", "tool")


# ---------------------------------------------------------------------------
# Drift tests against the running interpreter
# ---------------------------------------------------------------------------

SCRIPT_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")


def test_running_stdlib_names_are_subset_of_shadow_set():
    running = {
        n for n in sys.stdlib_module_names if SCRIPT_NAME_PATTERN.match(n)
    }
    assert running <= naming.STDLIB_SHADOW_NAMES


def test_running_keywords_are_subset_of_set_a():
    assert set(keyword.kwlist) <= naming.RESERVED_KEYWORDS_AND_IDENTIFIERS


# ---------------------------------------------------------------------------
# Contract shape
# ---------------------------------------------------------------------------


def test_reserved_is_union_of_a_and_b():
    assert naming.RESERVED == (
        naming.RESERVED_KEYWORDS_AND_IDENTIFIERS | naming.RESERVED_TYPE_NAMES
    )


def test_stdlib_shadow_union_size():
    assert len(naming.STDLIB_SHADOW_NAMES) == 219


def test_dependency_shadow_exact():
    assert naming.DEPENDENCY_SHADOW_NAMES == frozenset({
        "annotated_doc","annotated_types","exceptiongroup","iniconfig",
        "markdown_it","mdurl","packaging","pluggy","py","pydantic",
        "pydantic_core","pygments","pytest","rich","shellingham",
        "tomli","typer","typing_extensions","typing_inspection",
    })


def test_set_a_contains_eleven_identifiers():
    identifiers = {
        "help","self","app","main","args","typer","models","handlers",
        "dataclass","os","cli",
    }
    assert identifiers <= naming.RESERVED_KEYWORDS_AND_IDENTIFIERS
    assert len(naming.RESERVED_KEYWORDS_AND_IDENTIFIERS) == 35 + 11
