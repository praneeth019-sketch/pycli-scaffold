import pytest
from typer.testing import CliRunner

from oneshot.cli import app

runner = CliRunner()


@pytest.mark.skip(reason="not implemented")
def test_run_once() -> None:
    result = runner.invoke(app, ["run-once", "--help"])
    assert result.exit_code == 0
