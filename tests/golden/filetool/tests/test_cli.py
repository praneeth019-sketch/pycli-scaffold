import pytest
from typer.testing import CliRunner

from filetool.cli import app

runner = CliRunner()


@pytest.mark.skip(reason="not implemented")
def test_copy() -> None:
    result = runner.invoke(app, ["copy", "--help"])
    assert result.exit_code == 0


@pytest.mark.skip(reason="not implemented")
def test_list() -> None:
    result = runner.invoke(app, ["list", "--help"])
    assert result.exit_code == 0
