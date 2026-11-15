"""Walking-skeleton golden tests (T-013): byte comparison against tests/golden."""

import signal

import pytest

from golden_support import CASES, EIGHT_FILES, GOLDEN, generate, tree
from pycli_scaffold import cli


@pytest.fixture(autouse=True)
def _restore_signal_mask():
    saved = signal.pthread_sigmask(signal.SIG_BLOCK, [])
    yield
    signal.pthread_sigmask(signal.SIG_SETMASK, saved)


@pytest.mark.parametrize("fixture", sorted(CASES))
def test_generated_tree_matches_golden(tmp_path, fixture):
    golden_dir, folder, package = CASES[fixture]
    assert generate(fixture, tmp_path) == cli.EXIT_OK
    generated = tree(tmp_path / folder)
    golden = tree(GOLDEN / golden_dir)
    assert set(generated) == {p.format(pkg=package) for p in EIGHT_FILES}
    assert set(generated) == set(golden)
    for path in generated:
        assert generated[path] == golden[path], f"{path} differs from golden"


@pytest.mark.parametrize("fixture", sorted(CASES))
def test_two_runs_into_different_directories_are_identical(tmp_path, fixture):
    _, folder, _ = CASES[fixture]
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    assert generate(fixture, first) == cli.EXIT_OK
    assert generate(fixture, second) == cli.EXIT_OK
    assert tree(first / folder) == tree(second / folder)


@pytest.mark.parametrize("fixture", sorted(CASES))
def test_second_run_refused_and_folder_unchanged(tmp_path, fixture):
    _, folder, _ = CASES[fixture]
    assert generate(fixture, tmp_path) == cli.EXIT_OK
    before = tree(tmp_path / folder)
    assert generate(fixture, tmp_path) == cli.EXIT_OUTPUT_EXISTS
    assert tree(tmp_path / folder) == before
    leftovers = [p.name for p in tmp_path.iterdir() if p.name.startswith(".pycli-scaffold-")]
    assert leftovers == []
