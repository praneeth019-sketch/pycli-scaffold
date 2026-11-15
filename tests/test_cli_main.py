"""Tests for cli.py (T-012): usage, pipeline, exit codes, messages, --readme."""

import signal
import subprocess
import sys
from pathlib import Path

import pytest

from pycli_scaffold import cli
from pycli_scaffold.model import Missing
from pycli_scaffold.writer import OutputExists, WriteFailed

FIXTURES = Path(__file__).parent / "fixtures" / "specs"


@pytest.fixture(autouse=True)
def _restore_signal_mask():
    """A successful write leaves SIGINT/SIGTERM/SIGHUP blocked; restore per test."""
    saved = signal.pthread_sigmask(signal.SIG_BLOCK, [])
    yield
    signal.pthread_sigmask(signal.SIG_SETMASK, saved)


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _spec(directory: Path, text: str, name="spec.yaml") -> Path:
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


VALID = (FIXTURES / "filetool.yaml").read_text(encoding="utf-8")
INVALID = "tool:\n  name: filetool\n  description: d\ncommands: []\n"


# --- usage (exit 2) ---------------------------------------------------------

def test_no_arguments_is_usage_error(workdir, capsys):
    assert cli.main([]) == cli.EXIT_USAGE
    assert list(workdir.iterdir()) == []


def test_readme_with_spec_is_usage_error(workdir, capsys):
    spec = _spec(workdir, VALID)
    assert cli.main(["--readme", str(spec)]) == cli.EXIT_USAGE
    assert not (workdir / "filetool").exists()


def test_extra_argument_is_usage_error(workdir):
    spec = _spec(workdir, VALID)
    assert cli.main([str(spec), str(spec)]) == cli.EXIT_USAGE


def test_unknown_option_is_usage_error(workdir):
    assert cli.main(["--bogus"]) == cli.EXIT_USAGE


def test_abbreviated_option_rejected(workdir):
    assert cli.main(["--read"]) == cli.EXIT_USAGE


def test_help_exits_zero(workdir, capsys):
    assert cli.main(["--help"]) == cli.EXIT_OK
    assert "SPEC_PATH" in capsys.readouterr().out


# --- --readme ---------------------------------------------------------------

def test_readme_prints_payload(monkeypatch, capfdbinary):
    monkeypatch.setattr(cli, "_readme_payload", lambda: "# Readme body\n")
    assert cli.main(["--readme"]) == cli.EXIT_OK
    out, _ = capfdbinary.readouterr()
    assert out == b"# Readme body\n"


def test_readme_missing_payload_exits_five(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_readme_payload", lambda: None)
    assert cli.main(["--readme"]) == cli.EXIT_INTERNAL
    assert "README not available in this installation" in capsys.readouterr().err


def test_readme_does_not_touch_working_directory(workdir, monkeypatch):
    monkeypatch.setattr(cli, "_readme_payload", lambda: "x")
    before = sorted(workdir.iterdir())
    assert cli.main(["--readme"]) == cli.EXIT_OK
    assert sorted(workdir.iterdir()) == before


# --- spec errors (exit 1) and ordering ----------------------------------------

def test_missing_spec_exits_one_before_output_check(workdir, capsys):
    (workdir / "filetool").mkdir()
    assert cli.main([str(workdir / "missing.yaml")]) == cli.EXIT_SPEC_ERROR
    err = capsys.readouterr().err
    assert "cannot read file:" in err
    assert "already exists" not in err


def test_invalid_spec_exits_one_and_creates_nothing(workdir, capsys):
    spec = _spec(workdir, INVALID)
    assert cli.main([str(spec)]) == cli.EXIT_SPEC_ERROR
    err = capsys.readouterr().err
    assert f"{spec}: commands: commands must contain at least one command" in err
    assert err.rstrip().endswith("1 error(s); nothing written.")
    assert not (workdir / "filetool").exists()


def test_yaml_level_error_skips_validation(workdir, capsys):
    spec = _spec(workdir, "a: &x 1\nb: *x\n")
    assert cli.main([str(spec)]) == cli.EXIT_SPEC_ERROR
    err = capsys.readouterr().err
    assert "aliases are not supported" in err
    assert "missing required key" not in err


def test_yaml_errors_come_before_validator_errors(workdir, capsys):
    text = "tool: &t {name: x, description: d}\ncommands: []\n"
    spec = _spec(workdir, text)
    cli.main([str(spec)])
    lines = capsys.readouterr().err.strip().splitlines()
    assert "anchors" in lines[0] or "aliases" in lines[0]


def test_duplicate_key_and_schema_error_are_merged(workdir, capsys):
    text = VALID.replace("  name: filetool\n", "  name: filetool\n  name: other\n", 1)
    spec = _spec(workdir, text)
    assert cli.main([str(spec)]) == cli.EXIT_SPEC_ERROR
    err = capsys.readouterr().err
    assert "duplicate key 'name'" in err
    assert not (workdir / "filetool").exists()


def test_error_line_format_with_location(workdir, capsys):
    spec = _spec(workdir, VALID.replace("type: int", "type: list", 1))
    cli.main([str(spec)])
    assert f"{spec}: commands[0].arguments[2].type: must be one of str, int, float, bool (got 'list')" in capsys.readouterr().err


# --- success (exit 0) ---------------------------------------------------------

def test_valid_spec_creates_project_and_prints_next_steps(workdir, capsys):
    spec = _spec(workdir, VALID)
    assert cli.main([str(spec)]) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert out.startswith("Created ./filetool\nNext steps:\n  cd filetool\n  uv sync\n  uv run filetool --help\n")
    assert (workdir / "filetool" / "README.md").exists()
    assert (workdir / "filetool" / "src" / "filetool" / "cli.py").exists()


def test_second_run_refused_with_exit_three(workdir, capsys):
    spec = _spec(workdir, VALID)
    assert cli.main([str(spec)]) == cli.EXIT_OK
    assert cli.main([str(spec)]) == cli.EXIT_OUTPUT_EXISTS
    assert "output path './filetool' already exists; nothing written." in capsys.readouterr().err


def test_console_script_smoke(workdir):
    spec = _spec(workdir, VALID)
    script = Path(sys.executable).parent / "pycli-scaffold"
    result = subprocess.run(
        [str(script), str(spec)],
        cwd=workdir,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "Created ./filetool" in result.stdout
    assert (workdir / "filetool" / "README.md").exists()


# --- injected failures ----------------------------------------------------------

def test_output_exists_maps_to_three(workdir, monkeypatch, capsys):
    spec = _spec(workdir, VALID)

    def refuse(project, cwd, umask):
        raise OutputExists(str(cwd / project.folder_name))

    monkeypatch.setattr(cli, "write", refuse)
    assert cli.main([str(spec)]) == cli.EXIT_OUTPUT_EXISTS
    assert "output path './filetool' already exists; nothing written." in capsys.readouterr().err


def test_write_failed_maps_to_four(workdir, monkeypatch, capsys):
    spec = _spec(workdir, VALID)

    def fail(project, cwd, umask):
        raise WriteFailed("write 'README.md'", "No space left on device")

    monkeypatch.setattr(cli, "write", fail)
    assert cli.main([str(spec)]) == cli.EXIT_WRITE_FAILED
    assert "cannot create project: write 'README.md': No space left on device; nothing written." in capsys.readouterr().err


def test_write_failed_with_leftover_mentions_path(workdir, monkeypatch, capsys):
    spec = _spec(workdir, VALID)

    def fail(project, cwd, umask):
        raise WriteFailed("remove temporary folder", "busy", leftover="/tmp/.pycli-scaffold-x")

    monkeypatch.setattr(cli, "write", fail)
    assert cli.main([str(spec)]) == cli.EXIT_WRITE_FAILED
    assert "/tmp/.pycli-scaffold-x" in capsys.readouterr().err


def test_render_exception_maps_to_five(workdir, monkeypatch, capsys):
    spec = _spec(workdir, VALID)

    def broken(_spec):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "render", broken)
    assert cli.main([str(spec)]) == cli.EXIT_INTERNAL
    err = capsys.readouterr().err
    assert "internal error: boom" in err
    assert "Traceback" in err
    assert not (workdir / "filetool").exists()


@pytest.mark.parametrize(
    "exc, code",
    [
        (cli.Interrupted(signal.SIGTERM), cli.EXIT_SIGTERM),
        (cli.Interrupted(signal.SIGHUP), cli.EXIT_SIGHUP),
        (KeyboardInterrupt(), cli.EXIT_SIGINT),
    ],
)
def test_interrupts_map_to_signal_exit_codes(workdir, monkeypatch, capsys, exc, code):
    spec = _spec(workdir, VALID)

    def interrupted(*args, **kwargs):
        raise exc

    monkeypatch.setattr(cli, "validate", interrupted)
    assert cli.main([str(spec)]) == code
    assert "interrupted; nothing written." in capsys.readouterr().err


def test_signal_handlers_restored_after_main(workdir):
    before = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGHUP)}
    cli.main([str(workdir / "missing.yaml")])
    after = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGHUP)}
    assert before == after


def test_umask_is_read_and_passed_to_write(workdir, monkeypatch):
    seen = {}
    real_write = cli.write

    def spy(project, cwd, umask):
        seen["umask"] = umask
        return real_write(project, cwd, umask)

    import os

    monkeypatch.setattr(cli, "write", spy)
    previous = os.umask(0o027)
    try:
        assert cli.main([str(_spec(workdir, VALID))]) == cli.EXIT_OK
    finally:
        os.umask(previous)
    assert seen["umask"] == 0o027
