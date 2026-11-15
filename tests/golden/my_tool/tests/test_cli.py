import pytest
from typer.testing import CliRunner

from my_tool.cli import app

runner = CliRunner()


@pytest.mark.skip(reason="not implemented")
def test_list_files() -> None:
    result = runner.invoke(app, ["list-files", "--help"])
    assert result.exit_code == 0


@pytest.mark.skip(reason="not implemented")
def test_copy_all() -> None:
    result = runner.invoke(app, ["copy-all", "--help"])
    assert result.exit_code == 0
