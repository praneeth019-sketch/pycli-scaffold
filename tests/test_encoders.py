import ast
import sys

import pytest

from pycli_scaffold.encoders import (
    md_cell,
    md_text,
    one_line,
    py_default,
    py_str,
    toml_str,
)

if sys.version_info >= (3, 11):
    import tomllib
else:  # Python 3.10
    import tomli as tomllib


# Fixed corpus of adversarial strings. These round-trip through both the Python
# and TOML encoders, so a wrong escape shows up as a literal-eval or parse
# failure rather than a version-dependent difference.
CORPUS = [
    "",
    "plain text",
    "double \" quote",
    "single ' quote",
    "triple \"\"\" quotes \"\"\"",
    "backslash \\ here",
    "line\nbreak",
    "carriage\rreturn",
    "tab\tseparator",
    "braces {name} and percent %s and %d",
    "nul\x00byte",
    "c0 control \x07 bell",
    "c1 control \x85 nel",
    "del \x7f char",
    "line separator \u2028",
    "paragraph separator \u2029",
    "bidi \u202e override",
    "bidi isolate \u2066 here",
    "emoji \U0001f680 rocket",
    "non-ascii \u00e9\u00fc\u4e2d\u6587",
    "lone surrogate \ud800 here",
    "mixed {\'a\': 1} \\ % \x00 \udfff end",
]


@pytest.mark.parametrize("text", CORPUS)
def test_py_str_roundtrips(text):
    encoded = py_str(text)
    assert encoded.startswith('"') and encoded.endswith('"')
    assert ast.literal_eval(encoded) == text


def test_py_str_lone_surrogate_is_ascii_only():
    encoded = py_str("lone surrogate \ud800 here")
    assert encoded.isascii()
    assert ast.literal_eval(encoded) == "lone surrogate \ud800 here"


@pytest.mark.parametrize("text", CORPUS)
def test_toml_str_roundtrips(text):
    encoded = toml_str(text)
    parsed = tomllib.loads("v = " + encoded)["v"]
    assert parsed == text


@pytest.mark.parametrize(
    "text,expected",
    [
        ("  a   b\tc\n", "a b c"),
        ("\n\n", ""),
        ("already one line", "already one line"),
        ("a\u00a0b", "a b"),
    ],
)
def test_one_line(text, expected):
    assert one_line(text) == expected


def test_md_cell_escapes_pipe():
    assert md_cell("a|b") == "a\\|b"


def test_md_cell_collapses_then_escapes():
    assert md_cell("a  |  b\n") == "a \\| b"


def test_md_text_escapes_ascii_punctuation():
    assert md_text("# heading!") == "\\# heading\\!"
    assert md_text("a|b*c_d") == "a\\|b\\*c\\_d"


def test_md_text_leaves_letters_and_non_ascii():
    assert md_text("abc XYZ \u00e9") == "abc XYZ \u00e9"


# Fixed expected outputs that must not differ across Python versions.
FIXED_PY_STR = [
    ("a\"b", '"a\\\"b"'),
    ("a\\b", '"a\\\\b"'),
    ("a\nb", '"a\\nb"'),
    ("a\tb", '"a\\tb"'),
    ("\x00", '"\\x00"'),
    ("\x85", '"\\x85"'),
    ("\x7f", '"\\x7f"'),
    ("\u2028", '"\\u2028"'),
    ("\u202e", '"\\u202e"'),
    ("\ud800", '"\\ud800"'),
    ("\U0001f680", '"\U0001f680"'),
]


@pytest.mark.parametrize("text,expected", FIXED_PY_STR)
def test_py_str_fixed_outputs(text, expected):
    assert py_str(text) == expected


FIXED_TOML_STR = [
    ("a\"b", '"a\\\"b"'),
    ("a\\b", '"a\\\\b"'),
    ("a\nb", '"a\\u000Ab"'),
    ("\x00", '"\\u0000"'),
    ("\x7f", '"\\u007F"'),
    ("\x85", '"\x85"'),
]


@pytest.mark.parametrize("text,expected", FIXED_TOML_STR)
def test_toml_str_fixed_outputs(text, expected):
    assert toml_str(text) == expected


def test_py_default_str():
    assert py_default("str", 'a"b') == '"a\\\"b"'


def test_py_default_int():
    assert py_default("int", 3) == "3"


def test_py_default_float():
    assert py_default("float", 3) == "3.0"


def test_py_default_large_float():
    assert py_default("float", 1e300) == "1e+300"


def test_py_default_unknown_kind():
    with pytest.raises(ValueError):
        py_default("bool", True)
