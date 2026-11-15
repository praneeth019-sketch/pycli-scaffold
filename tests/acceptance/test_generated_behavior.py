"""Generated tool behaviour: handler inputs, defaults, escaping, annotations (T-015).

Needs PyPI or a populated uv cache (P-3), so the tests are marked ``network``.
Handler capture runs inside each generated environment through the
``harness/capture_inputs.py`` script.
"""

import dataclasses
import json
import os
import re

import pytest

from support import FIXTURES, HARNESS, scaffold, uv_run, uv_sync, write_spec

pytestmark = pytest.mark.network

CAPTURE = str(HARNESS / "capture_inputs.py")
PYTHON = "3.10"


def _sync_project(workdir, spec_path, folder):
    result = scaffold(spec_path, workdir)
    assert result.returncode == 0, result.stderr
    root = workdir / folder
    sync = uv_sync(root, PYTHON)
    assert sync.returncode == 0, sync.stderr
    return root


@pytest.fixture(scope="module")
def filetool(tmp_path_factory):
    return _sync_project(tmp_path_factory.mktemp("filetool"), FIXTURES / "filetool.yaml", "filetool")


@pytest.fixture(scope="module")
def shapes(tmp_path_factory):
    return _sync_project(tmp_path_factory.mktemp("shapes"), FIXTURES / "all_shapes.yaml", "my-tool")


@pytest.fixture(scope="module")
def oneshot(tmp_path_factory):
    return _sync_project(tmp_path_factory.mktemp("oneshot"), FIXTURES / "oneshot.yaml", "oneshot")


@pytest.fixture(scope="module")
def adversarial(tmp_path_factory):
    return _sync_project(tmp_path_factory.mktemp("adv"), FIXTURES / "adversarial.yaml", "adversarial")


def _capture(root, package, argv):
    result = uv_run(root, PYTHON, "python", CAPTURE, package, json.dumps(argv))
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def _normalized(text):
    return re.sub(r"\s+", " ", text).strip()


# --- AC-023: one input object per handler ------------------------------------

def test_handler_receives_one_input_object(filetool):
    data = _capture(filetool, "filetool", ["copy", "--src", "a", "--dst", "b"])
    assert data["exit"] == 0
    assert len(data["calls"]) == 1
    assert data["calls"][0]["type"] == "CopyInput"


# --- AC-030: model contract ------------------------------------------------

def test_copy_input_values_and_shape(filetool):
    data = _capture(filetool, "filetool", ["copy", "--src", "a", "--dst", "b"])
    call = data["calls"][0]
    assert call["values"] == {"src": "a", "dst": "b", "retries": 3, "overwrite": False}
    assert call["fields"] == ["src", "dst", "retries", "overwrite"]
    assert call["frozen"] is True
    assert call["has_post_init"] is False


def test_model_construction_rules(filetool):
    result = uv_run(filetool, PYTHON, "python", CAPTURE, "models", "filetool")
    assert result.returncode == 0, result.stderr
    checks = json.loads(result.stdout.strip().splitlines()[-1])
    assert checks["positional_raises"] is True
    assert checks["wrong_type_raises"] is False
    assert checks["frozen_assignment_raises"] is True
    assert checks["post_init"] is False
    assert checks["defaults"] == {"retries": 3, "overwrite": False}


def test_flag_given_is_true(filetool):
    data = _capture(filetool, "filetool", ["copy", "--src", "a", "--dst", "b", "--overwrite"])
    assert data["calls"][0]["values"]["overwrite"] is True


# --- AC-025 and AC-010 case 7: omitted optionals and defaults ---------------

def test_omitted_optional_reaches_handler_as_none(shapes):
    data = _capture(shapes, "my_tool", ["list-files", "--directory", "d"])
    assert data["exit"] == 0
    values = data["calls"][0]["values"]
    assert values["label"] is None


def test_defaults_used_when_options_omitted(shapes):
    data = _capture(shapes, "my_tool", ["list-files", "--directory", "d"])
    values = data["calls"][0]["values"]
    assert values["limit"] == 10
    assert values["threshold"] == 0.5
    assert values["scale"] == 2.0
    assert values["recursive"] is False


def test_command_name_is_hyphenated_and_script_exists(shapes):
    data = _capture(shapes, "my_tool", ["list-files", "--directory", "d"])
    assert data["exit"] == 0
    assert (shapes / ".venv" / "bin" / "my-tool").exists()


def test_no_option_commands_run(oneshot, shapes):
    once = _capture(oneshot, "oneshot", ["run-once"])
    assert once["exit"] == 0 and once["calls"][0]["type"] == "RunOnceInput"
    copy_all = _capture(shapes, "my_tool", ["copy-all"])
    assert copy_all["exit"] == 0
    assert copy_all["calls"][0]["type"] == "CopyAllInput"
    assert copy_all["calls"][0]["fields"] == []


# --- AC-010 case 14: 4300-digit default --------------------------------------

def test_4300_digit_int_default_is_accepted(tmp_path):
    big = "9" * 4300
    spec = write_spec(
        tmp_path,
        "tool:\n  name: bigdefault\n  description: Big default.\n"
        "commands:\n  - name: run\n    description: Run.\n    arguments:\n"
        "      - name: n\n        type: int\n        required: false\n"
        f"        default: {big}\n        description: Huge.\n",
    )
    gen = tmp_path / "gen"
    gen.mkdir()
    root = _sync_project(gen, spec, "bigdefault")
    help_result = uv_run(root, PYTHON, "bigdefault", "run", "--help")
    assert help_result.returncode == 0, help_result.stderr
    data = _capture(root, "bigdefault", ["run"])
    assert data["calls"][0]["values"]["n"] == int(big)


# --- AC-033 generated side: adversarial text ---------------------------------

def test_adversarial_help_round_trips(adversarial):
    tool = uv_run(adversarial, PYTHON, "adversarial", "--help")
    assert tool.returncode == 0, tool.stderr
    shown = _normalized(tool.stdout)
    for needle in [
        'Quotes " and """ triple, back\\slash, {__import__(\'os\')} and %s.',
        'Payload: "); import os; open("PWNED","w")#',
    ]:
        assert _normalized(needle) in shown, needle

    run = uv_run(adversarial, PYTHON, "adversarial", "run", "--help")
    assert run.returncode == 0, run.stderr
    shown_run = _normalized(run.stdout)
    assert _normalized('Run with "quotes", {braces} and a first line') in shown_run
    assert _normalized("second line with a tab and café.") in shown_run

    show = uv_run(adversarial, PYTHON, "adversarial", "show", "--help")
    assert show.returncode == 0, show.stderr
    assert "‮" in show.stdout and "‬" in show.stdout


def test_adversarial_default_is_a_literal_and_nothing_runs(adversarial):
    data = _capture(adversarial, "adversarial", ["run"])
    assert data["exit"] == 0
    assert data["calls"][0]["values"]["payload"] == '"); import os; open("PWNED","w")#'
    assert not (adversarial / "PWNED").exists()
    assert not os.path.exists("PWNED")


def test_sentinel_absent_after_help_and_command(adversarial):
    uv_run(adversarial, PYTHON, "adversarial", "--help")
    _capture(adversarial, "adversarial", ["run"])
    assert not (adversarial / "PWNED").exists()
