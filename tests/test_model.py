"""Tests for the shared spec model contracts in ``pycli_scaffold.model``."""

from __future__ import annotations

import dataclasses

import pytest

from pycli_scaffold.model import (
    Argument,
    Command,
    LoadResult,
    Missing,
    RenderedProject,
    Spec,
    SpecError,
    Tool,
)


class TestFrozen:
    def test_tool_is_frozen(self) -> None:
        tool = Tool(name="t", description="d")
        with pytest.raises(dataclasses.FrozenInstanceError):
            tool.name = "other"  # type: ignore[misc]

    def test_argument_is_frozen(self) -> None:
        arg = Argument(
            name="a", type_name="str", description="d", required=True, default=Missing
        )
        with pytest.raises(dataclasses.FrozenInstanceError):
            arg.required = False  # type: ignore[misc]

    def test_command_is_frozen(self) -> None:
        cmd = Command(name="c", description="d", arguments=())
        with pytest.raises(dataclasses.FrozenInstanceError):
            cmd.name = "other"  # type: ignore[misc]

    def test_spec_is_frozen(self) -> None:
        spec = Spec(tool=Tool(name="t", description="d"), commands=())
        with pytest.raises(dataclasses.FrozenInstanceError):
            spec.tool = Tool(name="x", description="y")  # type: ignore[misc]

    def test_spec_error_is_frozen(self) -> None:
        err = SpecError(location="", message="boom")
        with pytest.raises(dataclasses.FrozenInstanceError):
            err.message = "other"  # type: ignore[misc]

    def test_load_result_is_frozen(self) -> None:
        result = LoadResult(
            tree=None, yaml_errors=[], schema_allowed=False, tagged_nodes=frozenset()
        )
        with pytest.raises(dataclasses.FrozenInstanceError):
            result.schema_allowed = True  # type: ignore[misc]

    def test_rendered_project_is_frozen(self) -> None:
        project = RenderedProject(folder_name="proj", files=())
        with pytest.raises(dataclasses.FrozenInstanceError):
            project.folder_name = "other"  # type: ignore[misc]


class TestMissing:
    def test_missing_is_not_none(self) -> None:
        assert Missing is not None

    def test_missing_is_singleton(self) -> None:
        from pycli_scaffold.model import Missing as MissingAgain

        assert Missing is MissingAgain

    def test_missing_default_for_argument(self) -> None:
        arg = Argument(
            name="a", type_name="str", description="d", required=False
        )
        assert arg.default is Missing


class TestRenderedProjectPaths:
    def test_rejects_parent_component(self) -> None:
        with pytest.raises(ValueError):
            RenderedProject(folder_name="p", files=(("../x", b"data"),))

    def test_rejects_absolute_path(self) -> None:
        with pytest.raises(ValueError):
            RenderedProject(folder_name="p", files=(("/x", b"data"),))

    def test_rejects_backslash(self) -> None:
        with pytest.raises(ValueError):
            RenderedProject(folder_name="p", files=(("a\\b", b"data"),))

    def test_accepts_normal_relative_path(self) -> None:
        project = RenderedProject(
            folder_name="p", files=(("pkg/mod.py", b"data"),)
        )
        assert project.files == (("pkg/mod.py", b"data"),)


class TestBoolArgumentWithDefault:
    def test_bool_argument_with_default_is_representable(self) -> None:
        # The validator forbids this; the dataclass layer allows it.
        arg = Argument(
            name="flag",
            type_name="bool",
            description="d",
            required=False,
            default="yes",
        )
        assert arg.type_name == "bool"
        assert arg.default == "yes"
