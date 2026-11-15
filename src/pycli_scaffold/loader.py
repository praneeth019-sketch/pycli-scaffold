"""Strict YAML loader (T-006).

Implements TECHNICAL_DESIGN.md "Strict loader algorithm (DES-004)" steps 1 to
5.  ``load(path)`` never raises for problems in the user's file; every such
problem becomes a ``SpecError`` in the returned ``LoadResult``.

Schema validation is not done here (T-008).
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from pycli_scaffold.model import LoadResult, SpecError

_NODE_KIND = {
    yaml.ScalarNode: "scalar",
    yaml.SequenceNode: "sequence",
    yaml.MappingNode: "mapping",
}


class StrictLoader(yaml.SafeLoader):
    """SafeLoader that resolves only YAML 1.2 core implicit scalars.

    The resolver table is a new class attribute; ``yaml.SafeLoader`` globals
    are not modified.
    """


def _build_core_resolvers() -> dict:
    patterns = [
        (
            "tag:yaml.org,2002:null",
            re.compile(r"^(?:~|null|Null|NULL|)$"),
            list("~nN") + [""],
        ),
        (
            "tag:yaml.org,2002:bool",
            re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),
            list("tTfF"),
        ),
        (
            "tag:yaml.org,2002:int",
            re.compile(r"^(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)$"),
            list("-+0123456789"),
        ),
        (
            "tag:yaml.org,2002:float",
            re.compile(
                r"^(?:[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?"
                r"|[-+]?\.(?:inf|Inf|INF)"
                r"|\.(?:nan|NaN|NAN))$"
            ),
            list("-+0123456789."),
        ),
    ]
    table: dict = {}
    for tag, regexp, first_chars in patterns:
        for ch in first_chars:
            table.setdefault(ch, []).append((tag, regexp))
    return table


StrictLoader.yaml_implicit_resolvers = _build_core_resolvers()


def _location(mark) -> tuple[str, int, int]:
    line = mark.line + 1
    column = mark.column + 1
    return f"line {line}, column {column}", line, column


def _event_error(mark, message: str) -> SpecError:
    location, line, column = _location(mark)
    return SpecError(location=location, message=message, line=line, column=column)


def _read_text(path: Path) -> tuple[str | None, list[SpecError]]:
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        reason = exc.strerror or str(exc)
        return None, [SpecError(location="", message=f"cannot read file: {reason}")]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, [
            SpecError(
                location="",
                message=f"not valid UTF-8 (byte offset {exc.start})",
            )
        ]
    if text.startswith("﻿"):
        text = text[1:]
    return text, []


def _event_pass(text: str) -> tuple[list[SpecError], bool, bool, frozenset, bool]:
    """Run the event pass.

    Returns (errors, has_document, has_anchor_or_alias, tagged_nodes, fatal).
    ``fatal`` is True when a YAML syntax error stopped the pass.
    """
    errors: list[SpecError] = []
    tagged: set[tuple[int, str]] = set()
    documents = 0
    has_anchor_or_alias = False
    try:
        for event in yaml.parse(text, Loader=StrictLoader):
            if isinstance(event, yaml.DocumentStartEvent):
                documents += 1
                if documents > 1:
                    errors.append(
                        _event_error(
                            event.start_mark,
                            "multiple YAML documents are not allowed",
                        )
                    )
                continue
            if isinstance(event, yaml.AliasEvent):
                has_anchor_or_alias = True
                errors.append(_event_error(event.start_mark, "aliases are not supported"))
                continue
            if isinstance(event, (yaml.ScalarEvent, yaml.SequenceStartEvent, yaml.MappingStartEvent)):
                if event.anchor is not None:
                    has_anchor_or_alias = True
                    errors.append(
                        _event_error(event.start_mark, "anchors are not supported")
                    )
                if event.tag is not None:
                    kind = (
                        "scalar"
                        if isinstance(event, yaml.ScalarEvent)
                        else "sequence"
                        if isinstance(event, yaml.SequenceStartEvent)
                        else "mapping"
                    )
                    tagged.add((event.start_mark.index, kind))
                    errors.append(
                        _event_error(
                            event.start_mark,
                            "explicit YAML tags are not supported",
                        )
                    )
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        problem = getattr(exc, "problem", None) or str(exc)
        if mark is not None:
            location, line, column = _location(mark)
            message = f"invalid YAML at {location}: {problem}"
        else:
            line = column = None
            message = f"invalid YAML: {problem}"
        return (
            [SpecError(location="", message=message, line=line, column=column)],
            False,
            False,
            frozenset(),
            True,
        )
    return errors, documents > 0, has_anchor_or_alias, frozenset(tagged), False


def _key_text(node: yaml.ScalarNode) -> str:
    return str(node.value)


def _duplicate_pass(root: yaml.Node) -> list[SpecError]:
    errors: list[SpecError] = []
    seen_mappings: set[int] = set()
    stack: list[tuple[yaml.Node, str]] = [(root, "")]
    while stack:
        node, path = stack.pop()
        if isinstance(node, yaml.MappingNode):
            if id(node) in seen_mappings:
                continue
            seen_mappings.add(id(node))
            keys: set[tuple[str, str]] = set()
            for key_node, value_node in node.value:
                if isinstance(key_node, yaml.ScalarNode):
                    key_id = (key_node.tag, _key_text(key_node))
                    key_path = (
                        f"{path}.{_key_text(key_node)}" if path else _key_text(key_node)
                    )
                    if key_id in keys:
                        mark = key_node.start_mark
                        _, line, column = _location(mark)
                        errors.append(
                            SpecError(
                                location=key_path,
                                message=f"duplicate key '{_key_text(key_node)}'",
                                line=line,
                                column=column,
                            )
                        )
                    else:
                        keys.add(key_id)
                else:
                    key_path = path
                stack.append((value_node, key_path))
        elif isinstance(node, yaml.SequenceNode):
            if id(node) in seen_mappings:
                continue
            seen_mappings.add(id(node))
            for index, item in enumerate(node.value):
                stack.append((item, f"{path}[{index}]"))
    errors.sort(key=lambda e: (e.line or 0, e.column or 0))
    return errors


def load(path: Path | str) -> LoadResult:
    """Load a spec file under the strict YAML rules.

    Returns a ``LoadResult``; never raises for problems in the file.
    """
    text, read_errors = _read_text(Path(path))
    if text is None:
        return LoadResult(
            tree=None,
            yaml_errors=read_errors,
            schema_allowed=False,
            tagged_nodes=frozenset(),
        )

    events_errors, has_document, has_anchor_or_alias, tagged, fatal = _event_pass(text)
    if fatal:
        return LoadResult(
            tree=None,
            yaml_errors=events_errors,
            schema_allowed=False,
            tagged_nodes=frozenset(),
        )

    if not has_document:
        return LoadResult(
            tree=None,
            yaml_errors=[SpecError(location="", message="empty file")],
            schema_allowed=False,
            tagged_nodes=frozenset(),
        )

    tree = None
    compose_errors: list[SpecError] = []
    try:
        tree = next(iter(yaml.compose_all(text, Loader=StrictLoader)), None)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        problem = getattr(exc, "problem", None) or str(exc)
        if mark is not None:
            location, line, column = _location(mark)
            message = f"invalid YAML at {location}: {problem}"
        else:
            line = column = None
            message = f"invalid YAML: {problem}"
        return LoadResult(
            tree=None,
            yaml_errors=[SpecError(location="", message=message, line=line, column=column)],
            schema_allowed=False,
            tagged_nodes=frozenset(),
        )

    if tree is not None:
        compose_errors = _duplicate_pass(tree)

    all_errors = sorted(
        events_errors + compose_errors,
        key=lambda e: (e.line or 0, e.column or 0),
    )
    schema_allowed = tree is not None and not has_anchor_or_alias
    return LoadResult(
        tree=tree,
        yaml_errors=all_errors,
        schema_allowed=schema_allowed,
        tagged_nodes=tagged,
    )
