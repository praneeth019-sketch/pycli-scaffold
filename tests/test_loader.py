"""Tests for loader.py (T-006). Covers REQ-013, REQ-019, AC-013 (YAML scalar cases), AC-026(b), AC-031."""

import yaml

from pycli_scaffold import loader


def _write(tmp_path, data: bytes, name="spec.yaml"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _load(tmp_path, text: str, name="spec.yaml"):
    return loader.load(_write(tmp_path, text.encode("utf-8"), name))


def _messages(result):
    return [e.message for e in result.yaml_errors]


# --- Step 1: read -----------------------------------------------------------

def test_missing_path_is_one_read_error(tmp_path):
    result = loader.load(tmp_path / "missing.yaml")
    assert result.tree is None
    assert result.schema_allowed is False
    assert len(result.yaml_errors) == 1
    assert result.yaml_errors[0].message.startswith("cannot read file:")
    assert result.yaml_errors[0].location == ""


def test_directory_is_unreadable(tmp_path):
    result = loader.load(tmp_path)
    assert result.tree is None
    assert len(result.yaml_errors) == 1
    assert result.yaml_errors[0].message.startswith("cannot read file:")


def test_non_utf8_is_one_error(tmp_path):
    result = loader.load(_write(tmp_path, b"tool: \xff\xfe\n"))
    assert result.tree is None
    assert len(result.yaml_errors) == 1
    assert result.yaml_errors[0].message.startswith("not valid UTF-8 (byte offset ")


def test_bom_prefixed_valid_file_loads(tmp_path):
    result = loader.load(_write(tmp_path, b"\xef\xbb\xbfa: 1\n"))
    assert result.yaml_errors == []
    assert result.tree is not None
    assert result.schema_allowed is True


# --- Step 2: event pass ----------------------------------------------------

def test_empty_file(tmp_path):
    result = _load(tmp_path, "")
    assert result.tree is None
    assert _messages(result) == ["empty file"]
    assert result.yaml_errors[0].location == ""


def test_comment_only_file_is_empty(tmp_path):
    result = _load(tmp_path, "# just a comment\n# another\n")
    assert _messages(result) == ["empty file"]


def test_syntax_error_is_exactly_one_error(tmp_path):
    result = _load(tmp_path, "a: [1, 2\nb: 3\n")
    assert result.tree is None
    assert len(result.yaml_errors) == 1
    assert result.yaml_errors[0].message.startswith("invalid YAML at line ")
    assert ", column " in result.yaml_errors[0].message
    assert result.schema_allowed is False


def test_two_documents_error(tmp_path):
    result = _load(tmp_path, "a: 1\n---\nb: 2\n")
    assert "multiple YAML documents are not allowed" in _messages(result)
    assert result.tree is not None
    assert result.schema_allowed is True


def test_anchor_without_alias_is_yaml_level_error(tmp_path):
    result = _load(tmp_path, "a: &x 1\nb: 2\n")
    assert "anchors are not supported" in _messages(result)
    assert result.schema_allowed is False


def test_alias_reports_only_alias_error_when_schema_skipped(tmp_path):
    text = (
        "tool: &t {name: x, description: y}\n"
        "commands: [*t]\n"
    )
    result = _load(tmp_path, text)
    messages = _messages(result)
    assert "aliases are not supported" in messages
    assert result.schema_allowed is False
    assert all("missing" not in m for m in messages)


def test_explicit_str_tag_is_rejected_and_recorded(tmp_path):
    result = _load(tmp_path, "a: !!str 1\n")
    assert "explicit YAML tags are not supported" in _messages(result)
    assert len(result.tagged_nodes) == 1
    (index, kind), = result.tagged_nodes
    assert kind == "scalar"


def test_python_object_tag_is_not_constructed(tmp_path):
    result = _load(tmp_path, "a: !!python/object:os.system {}\n")
    assert "explicit YAML tags are not supported" in _messages(result)
    assert result.tree is not None


# --- Step 3: duplicate keys ------------------------------------------------

def test_duplicate_keys_reported_with_path(tmp_path):
    text = (
        "tool:\n"
        "  name: a\n"
        "  name: b\n"
        "commands:\n"
        "  - name: c\n"
        "    name: d\n"
    )
    result = _load(tmp_path, text)
    dups = [e for e in result.yaml_errors if e.message.startswith("duplicate key")]
    locations = sorted(e.location for e in dups)
    assert locations == ["commands[0].name", "tool.name"]
    assert result.schema_allowed is True


# --- Step 4: schema permission ---------------------------------------------

def test_clean_file_allows_schema(tmp_path):
    result = _load(tmp_path, "tool:\n  name: a\n")
    assert result.yaml_errors == []
    assert result.schema_allowed is True
    assert isinstance(result.tree, yaml.MappingNode)


# --- Step 5: scalar resolution ---------------------------------------------

def _tags_of(tmp_path):
    text = "- yes\n- on\n- True\n- TRUE\n- 017\n- 1_000\n- \"yes\"\n- 1e300\n- .inf\n- ~\n"
    result = _load(tmp_path, text)
    assert result.yaml_errors == []
    return [item.tag for item in result.tree.value]


def test_scalar_resolution_core_schema(tmp_path):
    tags = _tags_of(tmp_path)
    assert tags == [
        "tag:yaml.org,2002:str",   # yes
        "tag:yaml.org,2002:str",   # on
        "tag:yaml.org,2002:bool",  # True
        "tag:yaml.org,2002:bool",  # TRUE
        "tag:yaml.org,2002:int",   # 017
        "tag:yaml.org,2002:str",   # 1_000
        "tag:yaml.org,2002:str",   # "yes" quoted
        "tag:yaml.org,2002:float", # 1e300
        "tag:yaml.org,2002:float", # .inf
        "tag:yaml.org,2002:null",  # ~
    ]


def test_safe_loader_globals_not_mutated():
    # PyYAML's own SafeLoader still resolves YAML 1.1 booleans; StrictLoader does not.
    assert yaml.safe_load("a: yes") == {"a": True}
    assert loader.StrictLoader.yaml_implicit_resolvers is not yaml.SafeLoader.yaml_implicit_resolvers
