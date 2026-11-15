"""Tests for scalars.py (T-007). Covers AC-010 cases 3-14 and AC-033 rejections."""

import pytest

from pycli_scaffold import scalars


# --- scalar_kind -----------------------------------------------------------

@pytest.mark.parametrize(
    "tag, kind",
    [
        ("tag:yaml.org,2002:str", "str"),
        ("tag:yaml.org,2002:int", "int"),
        ("tag:yaml.org,2002:float", "float"),
        ("tag:yaml.org,2002:bool", "bool"),
        ("tag:yaml.org,2002:null", "null"),
        ("tag:yaml.org,2002:seq", "other"),
    ],
)
def test_scalar_kind(tag, kind):
    assert scalars.scalar_kind(tag) == kind


# --- AC-010 default type cases ----------------------------------------------

def test_int_default_string_rejected():  # case 3
    assert scalars.check_default("int", "str", "3") is not None


def test_int_default_bool_rejected():  # case 4
    assert scalars.check_default("int", "bool", "true") is not None


def test_float_default_bool_rejected():  # case 5
    assert scalars.check_default("float", "bool", "true") is not None


def test_float_default_int_accepted():  # case 6
    assert scalars.check_default("float", "int", "3") is None
    assert scalars.float_value("3") == 3.0


def test_int_default_int_accepted():  # case 7
    assert scalars.check_default("int", "int", "3") is None
    assert scalars.int_value("3") == 3


def test_float_default_huge_int_literal_rejected():  # case 8
    text = "1" + "0" * 400
    assert scalars.check_default("float", "int", text) is not None


@pytest.mark.parametrize("text", [".inf", "-.inf", ".nan"])
def test_float_default_non_finite_rejected(text):  # case 9
    assert scalars.check_default("float", "float", text) is not None


def test_float_default_above_2_53_rejected():  # case 10
    assert scalars.check_default("float", "int", "9007199254740993") is not None


def test_float_default_2_53_accepted():  # case 11
    assert scalars.check_default("float", "int", "9007199254740992") is None


def test_float_default_1e300_accepted():  # case 12
    assert scalars.check_default("float", "float", "1e300") is None
    assert scalars.float_value("1e300") == 1e300


def test_float_default_1e999_rejected():  # case 13
    assert scalars.check_default("float", "float", "1e999") is not None


# --- AC-010 case 14: digit cap ------------------------------------------------

def test_decimal_4300_digits_accepted():
    assert scalars.check_digit_cap("1" * 4300) is None


def test_decimal_4301_digits_rejected():
    msg = scalars.check_digit_cap("1" * 4301)
    assert msg == "integer has 4301 digits; at most 4300 are supported"


def test_negative_decimal_digit_cap_ignores_sign():
    assert scalars.check_digit_cap("-" + "1" * 4300) is None
    assert scalars.check_digit_cap("-" + "1" * 4301) is not None


def test_hex_value_over_4300_decimal_digits_rejected():
    # 16**3572 has about 4301 decimal digits.
    msg = scalars.check_digit_cap("0x" + "f" * 3572)
    assert msg is not None and "4300" in msg


def test_hex_value_under_cap_accepted():
    # 16**3571 - 1 has fewer than 4300 decimal digits.
    assert scalars.check_digit_cap("0x" + "f" * 3571) is None


def test_int_value_leading_zero_is_decimal():
    assert scalars.int_value("017") == 17


def test_int_value_prefixes():
    assert scalars.int_value("0o17") == 15
    assert scalars.int_value("0x1f") == 31
    assert scalars.int_value("-0x1f") == -31


# --- check_default for str and bool -------------------------------------------

def test_str_default_must_be_str():
    assert scalars.check_default("str", "str", "x") is None
    assert scalars.check_default("str", "int", "3") is not None


def test_bool_argument_cannot_have_default():
    assert scalars.check_default("bool", "bool", "true") is not None


# --- check_text (REQ-039) ---------------------------------------------------

@pytest.mark.parametrize("char", ["\f", "\x1b", "\r", "\x7f", "\x85"])
def test_control_characters_rejected_when_checked(char):
    assert scalars.check_text("a" + char + "b", control_checked=True) is not None


@pytest.mark.parametrize("char", ["\t", "\n"])
def test_tab_and_newline_accepted_when_checked(char):
    assert scalars.check_text("a" + char + "b", control_checked=True) is None


def test_control_characters_not_checked_when_disabled():
    assert scalars.check_text("a\x1bb", control_checked=False) is None


def test_surrogate_rejected_always():
    text = "a\ud800b"
    assert scalars.check_text(text, control_checked=False) is not None
    assert scalars.check_text(text, control_checked=True) is not None


def test_plain_text_accepted():
    assert scalars.check_text("hello, world ✓", control_checked=True) is None
