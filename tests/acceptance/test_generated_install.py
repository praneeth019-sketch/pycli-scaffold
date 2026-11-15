"""Generated project: install, tests, help, parse and stub behaviour (T-014).

Needs PyPI or a populated uv cache (prerequisite P-3), so every test is
marked ``network``.  Each fixture is generated into a temporary directory and
synced with uv for Python 3.10 and 3.14.
"""

import re
import sys
import sysconfig
from pathlib import Path

import pytest

from pycli_scaffold import naming
from support import FIXTURES, scaffold, tree_files, uv_run, uv_sync, write_spec  # noqa: F401

pytestmark = pytest.mark.network

PYTHONS = ("3.10", "3.14")

# fixture -> folder, package, expected skipped count, command descriptions and argument cases
CASES = {
    "filetool.yaml": {
        "folder": "filetool",
        "package": "filetool",
        "skipped": 2,
        "tool_description": "A small file utility used by the golden CLI tests.",
        "commands": {
            "copy": {
                "description": "Copy a file from one location to another.",
                "options": ["--src", "--dst", "--retries", "--overwrite"],
            },
            "list": {
                "description": "List the entries of a directory.",
                "options": ["--directory"],
            },
        },
        "ok": ["copy", "--src", "a", "--dst", "b"],
        "missing_required": ["copy", "--src", "a"],
        "wrong_type": ["copy", "--src", "a", "--dst", "b", "--retries", "x"],
        "positional": ["copy", "a", "--src", "a", "--dst", "b"],
        "reordered": (["copy", "--dst", "b", "--src", "a"], ["copy", "--src", "a", "--dst", "b"]),
    },
    "oneshot.yaml": {
        "folder": "oneshot",
        "package": "oneshot",
        "skipped": 1,
        "tool_description": None,
        "commands": {"run-once": {"description": None, "options": []}},
        "ok": ["run-once"],
        "missing_required": None,
        "wrong_type": None,
        "positional": ["run-once", "extra"],
        "reordered": None,
    },
    "all_shapes.yaml": {
        "folder": "my-tool",
        "package": "my_tool",
        "skipped": 2,
        "tool_description": "A tool that exercises every argument shape in one spec.",
        "commands": {
            "list-files": {
                "description": "List files under a directory subject to filters.",
                "options": ["--limit", "--directory", "--threshold", "--scale", "--recursive", "--label"],
            },
            "copy-all": {
                "description": "Copy every matched file into the destination directory.",
                "options": [],
            },
        },
        "ok": ["list-files", "--directory", "d"],
        "missing_required": ["list-files"],
        "wrong_type": ["list-files", "--directory", "d", "--limit", "x"],
        "positional": ["list-files", "d", "--directory", "d"],
        "reordered": (
            ["list-files", "--limit", "3", "--directory", "d"],
            ["list-files", "--directory", "d", "--limit", "3"],
        ),
    },
}


PARAMS = [(fixture, python) for fixture in CASES for python in PYTHONS]
IDS = [f"{fixture}-py{python}" for fixture, python in PARAMS]


@pytest.fixture(scope="module", params=PARAMS, ids=IDS)
def project(request, tmp_path_factory):
    fixture, python = request.param
    case = CASES[fixture]
    workdir = tmp_path_factory.mktemp("gen")
    result = scaffold(FIXTURES / fixture, workdir)
    assert result.returncode == 0, result.stderr
    root = workdir / case["folder"]
    sync = uv_sync(root, python)
    assert sync.returncode == 0, sync.stderr
    return {"root": root, "python": python, "case": case, "folder": case["folder"]}


def _run(project, *args):
    return uv_run(project["root"], project["python"], project["folder"], *args)


def _normalized(text):
    return re.sub(r"\s+", " ", text).strip()


def test_pytest_passes_with_everything_skipped(project):
    result = uv_run(project["root"], project["python"], "pytest", "-q", "-p", "no:cacheprovider")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"{project['case']['skipped']} skipped" in result.stdout


def test_tool_help_shows_description(project):
    result = _run(project, "--help")
    assert result.returncode == 0, result.stderr
    description = project["case"]["tool_description"]
    if description:
        assert _normalized(description) in _normalized(result.stdout)


def test_command_help_shows_description_and_options(project):
    for cli_name, command in project["case"]["commands"].items():
        result = _run(project, cli_name, "--help")
        assert result.returncode == 0, result.stderr
        shown = _normalized(result.stdout)
        if command["description"]:
            assert _normalized(command["description"]) in shown
        for option in command["options"]:
            assert option in result.stdout, (cli_name, option)


def test_stub_command_exits_one_with_not_implemented(project):
    result = _run(project, *project["case"]["ok"])
    assert result.returncode == 1, result.stdout + result.stderr
    assert "NotImplementedError" in result.stderr


def test_missing_required_option_is_usage_error(project):
    args = project["case"]["missing_required"]
    if args is None:
        pytest.skip("fixture has no required option")
    result = _run(project, *args)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "NotImplementedError" not in result.stderr


def test_wrong_type_is_usage_error(project):
    args = project["case"]["wrong_type"]
    if args is None:
        pytest.skip("fixture has no typed option")
    result = _run(project, *args)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "NotImplementedError" not in result.stderr


def test_positional_words_are_rejected(project):
    result = _run(project, *project["case"]["positional"])
    assert result.returncode == 2, result.stdout + result.stderr
    assert "NotImplementedError" not in result.stderr


def test_option_order_does_not_matter(project):
    reordered = project["case"]["reordered"]
    if reordered is None:
        pytest.skip("fixture has no reorder case")
    first, second = reordered
    a = _run(project, *first)
    b = _run(project, *second)
    assert a.returncode == b.returncode == 1
    assert "NotImplementedError" in a.stderr and "NotImplementedError" in b.stderr


def test_generated_environment_does_not_import_scaffolder(project):
    result = uv_run(project["root"], project["python"], "python", "-c", "import pycli_scaffold")
    assert result.returncode != 0


def test_file_set_is_the_eight_files_plus_uv_artifacts(project):
    package = project["case"]["package"]
    expected = {
        "README.md",
        "pyproject.toml",
        f"src/{package}/__init__.py",
        f"src/{package}/__main__.py",
        f"src/{package}/cli.py",
        f"src/{package}/models.py",
        f"src/{package}/handlers.py",
        "tests/test_cli.py",
    }
    allowed_prefixes = (".venv/", ".pytest_cache/")
    allowed_names = {"uv.lock"}
    found = set()
    for path in tree_files(project["root"]):
        if path in allowed_names or path.startswith(allowed_prefixes) or "__pycache__/" in path:
            continue
        found.add(path)
    assert found == expected


def test_installed_top_level_names_are_in_dependency_set(project):
    """DES-013 drift test 2: the generated environment's top-level import names."""
    script = (
        "import sysconfig, os; "
        "p = sysconfig.get_paths()['purelib']; "
        "print('\\n'.join(sorted(os.listdir(p))))"
    )
    result = uv_run(project["root"], project["python"], "python", "-c", script)
    assert result.returncode == 0, result.stderr
    names = set()
    for entry in result.stdout.split():
        if entry.endswith(".dist-info") or entry.endswith(".pth") or entry.startswith("_"):
            continue
        if entry.endswith(".py"):
            names.add(entry[:-3])
        elif "." not in entry:
            names.add(entry)
    names.discard(project["case"]["package"])
    assert names, "no installed top-level names found"
    assert names <= naming.DEPENDENCY_SHADOW_NAMES, sorted(names - naming.DEPENDENCY_SHADOW_NAMES)
