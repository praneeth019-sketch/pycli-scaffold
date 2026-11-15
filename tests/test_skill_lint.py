"""Lint for skills/scaffold-py-cli/SKILL.md (T-021, DES-014, AC-037).

The lint is a function so that a negative test can prove that each rule
rejects a bad copy of the skill.
"""

import keyword
import re
import shutil
from pathlib import Path

import pytest

from pycli_scaffold import naming

SKILL_DIR = Path(__file__).resolve().parent.parent / "skills" / "scaffold-py-cli"
SKILL = SKILL_DIR / "SKILL.md"

EXIT_CODES = ["0", "1", "2", "3", "4", "5", "130", "143", "129"]
NOT_INSTALLED = "uv tool install git+https://github.com/"
IDENTIFIERS = (
    "help", "self", "app", "main", "args", "typer", "models", "handlers",
    "dataclass", "os", "cli", "str", "int", "float", "bool",
)
CODE_SPAN = re.compile(r"`([^`]*)`")
TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$", re.M)
YAML_FENCE = re.compile(r"^```(yaml|yml)\s*$", re.M)


def lint(folder: Path) -> list:
    problems = []
    files = sorted(p.name for p in folder.iterdir())
    if files != ["SKILL.md"]:
        problems.append(f"folder must contain only SKILL.md, found {files}")
    text = (folder / "SKILL.md").read_text(encoding="utf-8")

    if not text.startswith("---\n"):
        problems.append("missing frontmatter")
    else:
        front = text.split("---\n", 2)[1]
        fields = dict(re.findall(r"^(\w+):\s*(.*)$", front, re.M))
        if set(fields) != {"name", "description"}:
            problems.append(f"frontmatter fields must be name and description, found {sorted(fields)}")
        if fields.get("name") != "scaffold-py-cli":
            problems.append("frontmatter name must be exactly scaffold-py-cli")
        if not fields.get("description", "").strip():
            problems.append("frontmatter description must be non-empty")

    if "pycli-scaffold --readme" not in text:
        problems.append("must name `pycli-scaffold --readme`")
    for code in EXIT_CODES:
        if not re.search(rf"`{code}`", text):
            problems.append(f"exit code {code} is not documented")
    if "Stop and ask the user" not in text or "never delete" not in text.lower():
        problems.append("exit-3 rule (stop, ask, never delete) is missing")
    if NOT_INSTALLED not in text:
        problems.append("not-installed instruction with the install command is missing")

    for match in TABLE_ROW.finditer(text):
        problems.append(f"table row found: {match.group(0).strip()}")
    for match in YAML_FENCE.finditer(text):
        problems.append(f"fenced {match.group(1)} block found")

    spans = CODE_SPAN.findall(text)
    for span in spans:
        if span.strip() in naming.RESERVED:
            problems.append(f"code span is a reserved name: `{span}`")
    prose = CODE_SPAN.sub(" ", text)
    for word in IDENTIFIERS:
        if re.search(rf"(?<![\w-]){word}(?![\w-])", prose):
            problems.append(f"reserved identifier used as a bare word: {word}")
    return problems


def test_real_skill_passes_lint():
    assert SKILL.exists()
    assert lint(SKILL_DIR) == []


def test_skill_folder_has_only_skill_md():
    assert sorted(p.name for p in SKILL_DIR.iterdir()) == ["SKILL.md"]


def _copy(tmp_path) -> Path:
    folder = tmp_path / "scaffold-py-cli"
    folder.mkdir()
    shutil.copy(SKILL, folder / "SKILL.md")
    return folder


def test_negative_table_row_fails(tmp_path):
    folder = _copy(tmp_path)
    with (folder / "SKILL.md").open("a", encoding="utf-8") as handle:
        handle.write("\n| 0 | success |\n")
    assert any("table row" in p for p in lint(folder))


def test_negative_yaml_fence_fails(tmp_path):
    folder = _copy(tmp_path)
    with (folder / "SKILL.md").open("a", encoding="utf-8") as handle:
        handle.write("\n```yaml\ntool:\n```\n")
    assert any("fenced yaml" in p for p in lint(folder))


def test_negative_reserved_code_span_fails(tmp_path):
    folder = _copy(tmp_path)
    with (folder / "SKILL.md").open("a", encoding="utf-8") as handle:
        handle.write("\nUse the word `class` carefully.\n")
    assert any("reserved name" in p for p in lint(folder))


def test_negative_bare_identifier_fails(tmp_path):
    folder = _copy(tmp_path)
    with (folder / "SKILL.md").open("a", encoding="utf-8") as handle:
        handle.write("\nThe typer library is used.\n")
    assert any("bare word: typer" in p for p in lint(folder))


def test_negative_extra_file_fails(tmp_path):
    folder = _copy(tmp_path)
    (folder / "notes.md").write_text("x", encoding="utf-8")
    assert any("only SKILL.md" in p for p in lint(folder))


def test_negative_missing_exit_code_fails(tmp_path):
    folder = _copy(tmp_path)
    text = (folder / "SKILL.md").read_text(encoding="utf-8").replace("`129`", "SIGHUP")
    (folder / "SKILL.md").write_text(text, encoding="utf-8")
    assert any("exit code 129" in p for p in lint(folder))
