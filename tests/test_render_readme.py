"""Tests for render_readme.py (T-010). Covers AC-020 and AC-033 (README text round trip)."""

import html as html_lib
import re
from pathlib import Path

import pytest
from markdown_it import MarkdownIt

from pycli_scaffold import encoders, loader, validator
from pycli_scaffold.model import Argument, Command, Missing, Spec, Tool
from pycli_scaffold.render_readme import render_readme

FIXTURES = Path(__file__).parent / "fixtures" / "specs"


def _fixture_spec(name):
    result = loader.load(FIXTURES / name)
    spec = validator.validate(result.tree, result.tagged_nodes)
    assert isinstance(spec, Spec)
    return spec


def _readme(spec) -> str:
    return render_readme(spec).decode("utf-8")


def _md() -> MarkdownIt:
    return MarkdownIt().enable("table")


def _plain(markdown_fragment: str) -> str:
    rendered = _md().render(markdown_fragment)
    text = re.sub(r"<[^>]+>", "", rendered)
    return re.sub(r"\s+", " ", html_lib.unescape(text)).strip()


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# --- structure ----------------------------------------------------------------

def test_section_order_is_fixed():
    text = _readme(_fixture_spec("filetool.yaml"))
    headings = re.findall(r"^(#{1,3} .+)$", text, flags=re.MULTILINE)
    assert headings == [
        "# filetool",
        "## Setup",
        "## Usage",
        "### copy",
        "### list",
        "## Development",
    ]


def test_ends_with_one_newline_and_is_lf():
    data = render_readme(_fixture_spec("filetool.yaml"))
    assert data.endswith(b"\n") and not data.endswith(b"\n\n")
    assert b"\r" not in data


def test_setup_and_development_commands():
    text = _readme(_fixture_spec("filetool.yaml"))
    assert "```bash\nuv sync\n```" in text
    assert "uv run filetool --help" in text
    assert "uv run pytest" in text
    assert "src/filetool/handlers.py" in text


# --- AC-020: usage lists tool, commands and options --------------------------

@pytest.mark.parametrize("fixture", ["filetool.yaml", "oneshot.yaml", "all_shapes.yaml"])
def test_every_command_and_option_in_usage(fixture):
    spec = _fixture_spec(fixture)
    text = _readme(spec)
    tool = spec.tool.name.replace("_", "-")
    for command in spec.commands:
        cli = command.name.replace("_", "-")
        assert f"### {cli}\n" in text
        usage_lines = [line for line in text.splitlines() if line.startswith(f"{tool} {cli}")]
        assert usage_lines, f"no usage line for {cli}"
        for argument in command.arguments:
            option = f"--{argument.name.replace('_', '-')}"
            assert option in usage_lines[0]


def test_usage_line_metavars_and_brackets():
    text = _readme(_fixture_spec("filetool.yaml"))
    assert "filetool copy --src <str> --dst <str> [--retries <int>] [--overwrite]" in text
    assert "filetool list --directory <str>" in text


def test_float_and_optional_usage():
    spec = Spec(
        tool=Tool("tool", "d"),
        commands=(
            Command(
                "run",
                "Run.",
                (
                    Argument("scale", "float", "S.", False, 2.0),
                    Argument("label", "str", "L.", False, Missing),
                    Argument("count", "int", "C.", True, Missing),
                ),
            ),
        ),
    )
    text = _readme(spec)
    assert "tool run [--scale <float>] [--label <str>] --count <int>" in text


def test_command_without_arguments_has_no_table():
    spec = _fixture_spec("oneshot.yaml")
    text = _readme(spec)
    assert "This command has no options." in text
    assert "| Option |" not in text


# --- options table -------------------------------------------------------------

def test_table_rows_match_header_column_count():
    html = _md().render(_readme(_fixture_spec("filetool.yaml")))
    tables = re.findall(r"<table>.*?</table>", html, flags=re.DOTALL)
    assert len(tables) == 2
    for table in tables:
        header_cells = len(re.findall(r"<th[ >]", table))
        for row in re.findall(r"<tr>.*?</tr>", table, flags=re.DOTALL):
            assert len(re.findall(r"<t[hd][ >]", row)) == header_cells == 5


def test_table_cells_for_types_required_and_defaults():
    text = _readme(_fixture_spec("filetool.yaml"))
    assert "| \\-\\-retries | int | no | 3 |" in text
    assert "| \\-\\-overwrite | flag | no | false |" in text
    assert "| \\-\\-src | str | yes |  |" in text


def test_float_default_column():
    spec = _fixture_spec("all_shapes.yaml")
    text = _readme(spec)
    assert "2.0" in _plain(text)  # scale defaults to 2.0 in the fixture


# --- REQ-039 / AC-033: Markdown round trip -------------------------------------

@pytest.mark.parametrize(
    "description",
    [
        "Plain text.",
        "Quotes \"double\" and 'single' and `ticks`.",
        "Braces {x} and percent %s and star *bold* and _under_.",
        "Pipe a|b in a cell.",
        "Angle <b>bold</b> and &amp; entity.",
        "Hash # and [link](http://example.com) text.",
        "Backslash \\ and tab\tand spaces   collapsed.",
    ],
)
def test_description_round_trips_through_markdown(description):
    spec = Spec(
        tool=Tool("tool", description),
        commands=(
            Command(
                "run",
                description,
                (Argument("x", "str", description, True, Missing),),
            ),
        ),
    )
    text = _readme(spec)
    plain = _plain(encoders.md_text(encoders.one_line(description)))
    assert plain == _normalize(description)
    assert "<b>" not in _md().render(text)


def test_pipe_survives_in_table_cell():
    spec = Spec(
        tool=Tool("tool", "d"),
        commands=(
            Command(
                "run",
                "Run.",
                (Argument("x", "str", "a|b", True, Missing),),
            ),
        ),
    )
    html = _md().render(_readme(spec))
    assert "a|b" in html_lib.unescape(html)


def test_no_raw_html_from_spec_text():
    spec = Spec(
        tool=Tool("tool", "<script>alert(1)</script>"),
        commands=(Command("run", "<img src=x>", ()),),
    )
    html = _md().render(_readme(spec))
    assert "<script>" not in html
    assert "<img" not in html
