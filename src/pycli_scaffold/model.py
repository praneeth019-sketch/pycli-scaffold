"""Immutable spec model and shared result contracts for pycli-scaffold.

This module defines the data contracts shared by every later component
(loader, validator, renderer, CLI).  It contains data only: no parsing,
no validation, no rendering logic.

Producers/consumers
-------------------

``Missing``
    Sentinel used as the *absence* of a value, deliberately distinct from
    ``None``.  Produced by the loader when a YAML key is omitted; consumed by
    the validator and the renderer to distinguish "not specified" from an
explicit null.

``Tool``
    Produced by the loader/validator (T-008, T-011); consumed by the renderer
    (T-012) and the CLI.

``Argument``
    Produced by the loader/validator; consumed by the validator, renderer and
    CLI.  ``type_name`` is one of ``'str'``, ``'int'``, ``'float'``,
    ``'bool'``.  A ``bool`` argument has ``required=False`` and
    ``default=Missing``; the validator enforces this, not this layer.

``Command``
    Produced by the loader/validator; consumed by the validator, renderer and
    CLI.

``Spec``
    Top-level model produced by the loader; consumed by the validator and the
    renderer.  ``Spec`` requires at least one command; the validator enforces
    this, not this layer.

``SpecError``
    Produced by the loader (T-008) and validator (T-011); consumed by the CLI
    (T-009) for diagnostics.  ``location`` is ``line L, column C`` for
    event-level errors with ``line``/``column`` set, and the empty string for
    single-error forms (file read failure, empty file).

``LoadResult``
    Produced by the loader (T-008); consumed by the validator and CLI.
    ``tree`` is a PyYAML composed node (or ``None`` when loading failed),
    ``yaml_errors`` carries loader diagnostics, ``schema_allowed`` reports
    whether a ``yaml-language-server`` schema comment is permitted, and
    ``tagged_nodes`` is the set of ``(start-mark character index, node kind)``
    pairs for nodes whose source carried an explicit tag.

``RenderedProject``
    Produced by the renderer (T-012); consumed by the CLI/writer.  Its
    constructor rejects absolute paths, ``..`` path components and backslashes
    in any file path, raising ``ValueError``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, FrozenSet, List, Optional, Tuple, Union

import yaml


class _Missing:
    """Type of the :data:`Missing` singleton sentinel (distinct from ``None``)."""

    _instance = None

    def __new__(cls) -> "_Missing":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "Missing"

    def __copy__(self) -> "_Missing":
        return self

    def __deepcopy__(self, memo: Any) -> "_Missing":
        return self

    def __reduce__(self) -> Any:
        return (_Missing, ())


#: Singleton sentinel meaning "no value supplied". Distinct from ``None``.
Missing = _Missing()

#: Allowed values for :attr:`Argument.type_name`.
TYPE_NAMES: Tuple[str, ...] = ("str", "int", "float", "bool")

#: Allowed types for :attr:`Argument.default`.
DefaultValue = Union[_Missing, str, int, float]


@dataclass(frozen=True)
class Tool:
    """A generated CLI tool.

    Producer: loader/validator (T-008, T-011).  Consumers: validator,
    renderer (T-012), CLI.
    """

    name: str
    description: str


@dataclass(frozen=True)
class Argument:
    """A single command argument.

    Producer: loader/validator.  Consumers: validator, renderer, CLI.

    ``type_name`` is one of ``'str'``, ``'int'``, ``'float'``, ``'bool'``.
    A ``bool`` argument has ``required=False`` and ``default=Missing``; the
    validator enforces this, not this layer.
    """

    name: str
    type_name: str
    description: str
    required: bool
    default: DefaultValue = Missing


@dataclass(frozen=True)
class Command:
    """A single command belonging to a :class:`Tool`.

    Producer: loader/validator.  Consumers: validator, renderer, CLI.
    """

    name: str
    description: str
    arguments: Tuple[Argument, ...]


@dataclass(frozen=True)
class Spec:
    """Top-level specification: one tool with one or more commands.

    Producer: loader (T-008).  Consumers: validator (T-011), renderer (T-012),
    CLI (T-009).  At least one command is enforced by the validator, not here.
    """

    tool: Tool
    commands: Tuple[Command, ...]


@dataclass(frozen=True)
class SpecError:
    """A structured loader/validator diagnostic.

    Producer: loader (T-008) and validator (T-011).  Consumer: CLI (T-009).

    For event-level errors ``location`` is ``line L, column C`` with ``line``
    and ``column`` set.  Single-error forms (file read failure, empty file)
    use an empty location string.
    """

    location: str
    message: str
    line: Optional[int] = None
    column: Optional[int] = None


@dataclass(frozen=True)
class LoadResult:
    """Outcome of loading a spec document.

    Producer: loader (T-008).  Consumers: validator (T-011), CLI (T-009).

    ``tree`` is the PyYAML composed node (``None`` when loading failed),
    ``yaml_errors`` holds loader diagnostics, ``schema_allowed`` reports
    whether a ``yaml-language-server`` schema comment is permitted, and
    ``tagged_nodes`` is the set of ``(start-mark character index, node kind)``
    pairs for nodes whose source carried an explicit tag.
    """

    tree: Optional[yaml.Node]
    yaml_errors: List[SpecError]
    schema_allowed: bool
    tagged_nodes: FrozenSet[Tuple[int, str]]


@dataclass(frozen=True)
class RenderedProject:
    """A rendered project ready to be written to disk.

    Producer: renderer (T-012).  Consumer: CLI/writer (T-009).

    ``files`` pairs a relative path with its bytes.  Paths must be relative,
    must not contain ``..`` components or backslashes; the constructor raises
    ``ValueError`` otherwise.
    """

    folder_name: str
    files: Tuple[Tuple[str, bytes], ...]

    def __post_init__(self) -> None:
        for path, _content in self.files:
            _check_relative_path(path)


def _check_relative_path(path: str) -> None:
    """Raise ``ValueError`` unless ``path`` is a safe relative path."""
    if not isinstance(path, str) or path == "":
        raise ValueError(f"file path must be a non-empty string: {path!r}")
    if path.startswith("/"):
        raise ValueError(f"file path must be relative, not absolute: {path!r}")
    if "\\" in path:
        raise ValueError(f"file path must not contain backslashes: {path!r}")
    parts = path.split("/")
    if ".." in parts:
        raise ValueError(f"file path must not contain '..' components: {path!r}")
