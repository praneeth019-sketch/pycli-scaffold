"""Validator: schema and rule walk over the loader's tree (T-008).

Entry point::

    validate(tree, tagged_nodes) -> Spec | list[SpecError]

``tree`` is ``LoadResult.tree`` and ``tagged_nodes`` is ``LoadResult.tagged_nodes``.
The walk is depth-first in field order; errors are collected in traversal
order.  Locations are index paths such as ``commands[0].arguments[2].default``;
the root uses ``<root>``.

Tagged nodes (explicit YAML tags) were already reported by the loader and are
skipped here.  If a tagged node was skipped and the validator found no errors
of its own, ``validate`` returns ``[]``: the caller must check the loader's
errors, which then contain the tag error.  The CLI does this (T-012).

Conversion of scalars goes through ``scalars`` only; no PyYAML constructors
are used.  Names go through ``naming.check_name``.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

import yaml

from pycli_scaffold import naming, scalars
from pycli_scaffold.model import Argument, Command, Missing, Spec, SpecError, Tool

#: Argument types accepted by the scaffolder (REQ-006). T-020 imports this.
SUPPORTED_TYPES = ("str", "int", "float", "bool")

_ROOT_KEYS = ("tool", "commands")
_TOOL_KEYS = ("name", "description")
_COMMAND_KEYS = ("name", "description", "arguments")
_ARGUMENT_KEYS = ("name", "type", "description", "required", "default")


def _describe(node: yaml.Node) -> str:
    """Short kind name for messages: a scalar kind, ``sequence`` or ``mapping``."""
    if isinstance(node, yaml.SequenceNode):
        return "sequence"
    if isinstance(node, yaml.MappingNode):
        return "mapping"
    return scalars.scalar_kind(node.tag)


def _node_kind(node: yaml.Node) -> str:
    if isinstance(node, yaml.SequenceNode):
        return "sequence"
    if isinstance(node, yaml.MappingNode):
        return "mapping"
    return "scalar"


def _join(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def _loc(path: str) -> str:
    return path if path else "<root>"


class _Validator:
    def __init__(self, tagged: frozenset) -> None:
        self.tagged = tagged
        self.errors: list[SpecError] = []
        self.skipped = False

    # -- helpers -----------------------------------------------------------

    def error(self, location: str, message: str) -> None:
        self.errors.append(SpecError(location=location, message=message))

    def is_tagged(self, node: yaml.Node) -> bool:
        key = (node.start_mark.index, _node_kind(node))
        if key in self.tagged:
            self.skipped = True
            return True
        return False

    def cap_ok(self, node: yaml.Node, location: str) -> bool:
        """Apply the 4300-digit cap to int-resolved scalars before any use."""
        if isinstance(node, yaml.ScalarNode) and _describe(node) == "int":
            message = scalars.check_digit_cap(node.value)
            if message is not None:
                self.error(location, message)
                return False
        return True

    def mapping(
        self,
        node: yaml.Node,
        path: str,
        allowed: Tuple[str, ...],
        required: Tuple[str, ...],
    ) -> Tuple[Optional[Dict[str, yaml.Node]], bool]:
        """Check a mapping's keys. Returns (fields, has_tagged_child).

        Fields hold the first occurrence of each string key; later repeats are
        ignored (the loader reports them).  ``fields`` is None when the node is
        not a mapping.
        """
        location = _loc(path)
        if self.is_tagged(node):
            return None, True
        if not isinstance(node, yaml.MappingNode):
            self.error(location, f"must be a mapping (got {_describe(node)})")
            return None, False

        fields: Dict[str, yaml.Node] = {}
        seen_keys: set[str] = set()
        has_tagged = False
        for key_node, value_node in node.value:
            if self.is_tagged(key_node):
                has_tagged = True
                continue
            if not (isinstance(key_node, yaml.ScalarNode) and _describe(key_node) == "str"):
                if self.cap_ok(key_node, location):
                    self.error(location, f"keys must be strings (got {_describe(key_node)})")
                continue
            key = key_node.value
            if key in seen_keys:
                continue
            seen_keys.add(key)
            if key not in allowed:
                self.error(_join(path, key), "unknown key")
                continue
            fields[key] = value_node
            if self.is_tagged(value_node):
                has_tagged = True

        if not has_tagged:
            for key in required:
                if key not in fields:
                    self.error(location, f"missing required key '{key}'")
        return fields, has_tagged

    def text_field(
        self, fields: Dict[str, yaml.Node], key: str, path: str, control: bool
    ) -> Optional[str]:
        node = fields.get(key)
        if node is None:
            return None
        location = _join(path, key)
        if self.is_tagged(node) or not self.cap_ok(node, location):
            return None
        if _describe(node) != "str":
            self.error(location, f"must be a string (got {_describe(node)})")
            return None
        message = scalars.check_text(node.value, control_checked=control)
        if message is not None:
            self.error(location, message)
            return None
        return node.value

    def name_field(self, fields: Dict[str, yaml.Node], path: str, kind: str) -> Optional[str]:
        name = self.text_field(fields, "name", path, control=False)
        if name is None:
            return None
        reason = naming.check_name(name, kind)
        if reason is not None:
            self.error(_join(path, "name"), reason)
            return None
        return name

    def type_field(self, fields: Dict[str, yaml.Node], path: str) -> Optional[str]:
        node = fields.get("type")
        if node is None:
            return None
        location = _join(path, "type")
        if self.is_tagged(node) or not self.cap_ok(node, location):
            return None
        if _describe(node) == "str" and node.value in SUPPORTED_TYPES:
            return node.value
        got = f"'{node.value}'" if _describe(node) == "str" else _describe(node)
        self.error(location, f"must be one of {', '.join(SUPPORTED_TYPES)} (got {got})")
        return None

    def bool_field(self, fields: Dict[str, yaml.Node], key: str, path: str) -> Optional[bool]:
        node = fields.get(key)
        if node is None:
            return None
        location = _join(path, key)
        if self.is_tagged(node) or not self.cap_ok(node, location):
            return None
        if _describe(node) != "bool":
            self.error(location, f"must be a YAML bool (got {_describe(node)})")
            return None
        return node.value.lower() == "true"

    # -- structure ---------------------------------------------------------

    def tool(self, node: yaml.Node, path: str) -> Optional[Tool]:
        fields, _ = self.mapping(node, path, _TOOL_KEYS, _TOOL_KEYS)
        if fields is None:
            return None
        before = len(self.errors)
        name = self.name_field(fields, path, "tool")
        description = self.text_field(fields, "description", path, control=True)
        if len(self.errors) != before or name is None or description is None:
            return None
        return Tool(name=name, description=description)

    def default_value(
        self,
        node: yaml.Node,
        path: str,
        type_name: str,
    ):
        """Check and convert a default. Returns the value, or None on error."""
        location = _join(path, "default")
        if self.is_tagged(node) or not self.cap_ok(node, location):
            return None
        kind = _describe(node)
        message = scalars.check_default(type_name, kind, node.value if isinstance(node, yaml.ScalarNode) else "")
        if message is not None:
            self.error(location, message)
            return None
        if type_name == "str":
            message = scalars.check_text(node.value, control_checked=True)
            if message is not None:
                self.error(location, message)
                return None
            return node.value
        if type_name == "int":
            return scalars.int_value(node.value)
        # float: an int literal converts exactly (checked against 2**53 above)
        if kind == "int":
            return float(scalars.int_value(node.value))
        return scalars.float_value(node.value)

    def argument(self, node: yaml.Node, path: str) -> Optional[Argument]:
        fields, has_tagged = self.mapping(node, path, _ARGUMENT_KEYS, ("name", "type", "description"))
        if fields is None:
            return None
        before = len(self.errors)
        name = self.name_field(fields, path, "argument")
        type_name = self.type_field(fields, path)
        description = self.text_field(fields, "description", path, control=True)

        required: Optional[bool]
        default = Missing
        if type_name == "bool":
            if "required" in fields:
                self.error(_join(path, "required"), "bool arguments cannot have 'required'")
            if "default" in fields:
                self.error(_join(path, "default"), "bool arguments cannot have a default")
            required = False
        else:
            if "required" in fields:
                required = self.bool_field(fields, "required", path)
            else:
                required = None
                if type_name is not None and not has_tagged:
                    self.error(_loc(path), "missing required key 'required'")
            if "default" in fields:
                if required is True:
                    node = fields["default"]
                    if not self.is_tagged(node):
                        self.error(_join(path, "default"), "default is allowed only when 'required' is false")
                elif type_name is not None:
                    value = self.default_value(fields["default"], path, type_name)
                    if value is not None:
                        default = value

        if len(self.errors) != before or name is None or type_name is None:
            return None
        if description is None or required is None:
            return None
        return Argument(
            name=name,
            type_name=type_name,
            description=description,
            required=required,
            default=default,
        )

    def arguments(self, node: yaml.Node, path: str) -> Optional[Tuple[Argument, ...]]:
        location = _join(path, "arguments")
        if self.is_tagged(node):
            return None
        if not isinstance(node, yaml.SequenceNode):
            self.error(location, f"must be a sequence (got {_describe(node)})")
            return None
        result: list[Argument] = []
        first_index: dict[str, int] = {}
        for index, item in enumerate(node.value):
            item_path = f"{location}[{index}]"
            argument = self.argument(item, item_path)
            if argument is None:
                continue
            if argument.name in first_index:
                self.error(
                    item_path,
                    f"duplicate argument name '{argument.name}' "
                    f"(same as arguments[{first_index[argument.name]}])",
                )
                continue
            first_index[argument.name] = index
            result.append(argument)
        return tuple(result)

    def command(self, node: yaml.Node, path: str) -> Optional[Command]:
        fields, _ = self.mapping(node, path, _COMMAND_KEYS, ("name", "description"))
        if fields is None:
            return None
        before = len(self.errors)
        name = self.name_field(fields, path, "command")
        description = self.text_field(fields, "description", path, control=True)
        arguments: Optional[Tuple[Argument, ...]] = ()
        if "arguments" in fields:
            arguments = self.arguments(fields["arguments"], path)
        if len(self.errors) != before or name is None or description is None or arguments is None:
            return None
        return Command(name=name, description=description, arguments=arguments)

    def commands(self, node: yaml.Node) -> Optional[Tuple[Command, ...]]:
        location = "commands"
        if self.is_tagged(node):
            return None
        if not isinstance(node, yaml.SequenceNode):
            self.error(location, f"must be a sequence (got {_describe(node)})")
            return None
        if len(node.value) == 0:
            self.error(location, "commands must contain at least one command")
            return None
        result: list[Command] = []
        by_name: dict[str, int] = {}
        by_class: dict[str, int] = {}
        for index, item in enumerate(node.value):
            command_path = f"commands[{index}]"
            command = self.command(item, command_path)
            if command is None:
                continue
            if command.name in by_name:
                self.error(
                    command_path,
                    f"duplicate command name '{command.name}' "
                    f"(same as commands[{by_name[command.name]}])",
                )
                continue
            class_name = naming.class_name(command.name)
            if class_name in by_class:
                self.error(
                    command_path,
                    f"command class name '{class_name}' collides with "
                    f"commands[{by_class[class_name]}]",
                )
                continue
            by_name[command.name] = index
            by_class[class_name] = index
            result.append(command)
        return tuple(result)


def validate(tree, tagged_nodes=frozenset()):
    """Validate the loader's tree. Returns a ``Spec``, or the list of errors."""
    if tree is None:
        return [SpecError(location="<root>", message="no document to validate")]

    walker = _Validator(frozenset(tagged_nodes))
    fields, _ = walker.mapping(tree, "", _ROOT_KEYS, _ROOT_KEYS)
    tool = None
    commands = None
    if fields is not None:
        if "tool" in fields:
            tool = walker.tool(fields["tool"], "tool")
        if "commands" in fields:
            commands = walker.commands(fields["commands"])

    if walker.errors:
        return walker.errors
    if walker.skipped:
        # Tagged nodes were skipped; the loader reports them. See module docstring.
        return []
    if tool is None or commands is None:
        return [SpecError(location="<root>", message="spec could not be read")]
    return Spec(tool=tool, commands=commands)
