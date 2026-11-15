"""Scalar conversion and value rules (T-007).

Contract consumed by the validator (T-008):

* ``scalar_kind(tag)`` -- map a resolved YAML tag to ``str``, ``int``,
  ``float``, ``bool``, ``null`` or ``other``.
* ``check_digit_cap(text)`` -- REQ-009 / D-26 digit cap; call before conversion.
* ``int_value(text)`` / ``float_value(text)`` -- conversions; call only after
  the relevant checks have passed.
* ``check_default(type_name, kind, text)`` -- default type and value rules for
  an argument.
* ``check_text(text, control_checked)`` -- REQ-039 surrogate and control rules.

Each check returns ``None`` when the value is acceptable, otherwise a message
that the validator prefixes with the location.  Functions here never call
PyYAML constructors and never use ``repr``.
"""

from __future__ import annotations

import math
import unicodedata

DIGIT_CAP = 4300
INT_SAFE_LIMIT = 2**53

_TAG_TO_KIND = {
    "tag:yaml.org,2002:str": "str",
    "tag:yaml.org,2002:int": "int",
    "tag:yaml.org,2002:float": "float",
    "tag:yaml.org,2002:bool": "bool",
    "tag:yaml.org,2002:null": "null",
}

_FLOAT_SPECIAL = {
    ".inf": math.inf,
    "+.inf": math.inf,
    "-.inf": -math.inf,
    ".nan": math.nan,
}


def scalar_kind(tag: str) -> str:
    """Return the scalar kind for a resolved YAML tag."""
    return _TAG_TO_KIND.get(tag, "other")


def _split_sign(text: str) -> tuple[str, str]:
    if text[:1] in ("+", "-"):
        return text[0], text[1:]
    return "", text


def _int_base(body: str) -> int:
    lowered = body[:2].lower()
    if lowered == "0o":
        return 8
    if lowered == "0x":
        return 16
    return 10


def check_digit_cap(text: str) -> str | None:
    """Apply the 4300-digit cap to an int-resolved scalar's text.

    Decimal text is counted directly.  Hex and octal text is converted with
    ``int(text, base)`` and compared against ``10**4300`` without ``str()``.
    """
    _, body = _split_sign(text)
    base = _int_base(body)
    if base == 10:
        digits = len(body)
        if digits > DIGIT_CAP:
            return f"integer has {digits} digits; at most {DIGIT_CAP} are supported"
        return None

    digits_text = body[2:]
    value = int(digits_text, base)
    if value >= 10**DIGIT_CAP:
        return (
            "integer value has more than "
            f"{DIGIT_CAP} decimal digits; at most {DIGIT_CAP} are supported"
        )
    return None


def int_value(text: str) -> int:
    """Convert int-resolved text. Call only after ``check_digit_cap`` passed."""
    sign, body = _split_sign(text)
    base = _int_base(body)
    digits = body[2:] if base != 10 else body
    value = int(digits, base)
    return -value if sign == "-" else value


def float_value(text: str) -> float:
    """Convert float-resolved text to a Python float (may be inf or nan)."""
    if text in _FLOAT_SPECIAL:
        return _FLOAT_SPECIAL[text]
    return float(text)


def check_default(type_name: str, kind: str, text: str) -> str | None:
    """Check an argument default against its declared type.

    ``kind`` is the scalar kind from :func:`scalar_kind`; ``text`` is the
    scalar's source text.  Bool arguments never take a default.
    """
    if type_name == "bool":
        return "bool arguments cannot have a default"

    if type_name == "str":
        if kind != "str":
            return f"default for a str argument must be a string; got {kind}"
        return None

    if type_name == "int":
        if kind != "int":
            return f"default for an int argument must be an integer; got {kind}"
        return check_digit_cap(text)

    if type_name == "float":
        if kind == "int":
            cap = check_digit_cap(text)
            if cap is not None:
                return cap
            if abs(int_value(text)) > INT_SAFE_LIMIT:
                return (
                    "integer default for a float argument is larger than 2**53; "
                    "use a float literal or a smaller integer"
                )
            return None
        if kind == "float":
            if text in _FLOAT_SPECIAL and not math.isfinite(_FLOAT_SPECIAL[text]):
                return "float default must be finite; got a non-finite value"
            value = float_value(text)
            if not math.isfinite(value):
                return "float default must be finite; the literal is out of range"
            return None
        return f"default for a float argument must be a number; got {kind}"

    return f"unknown argument type '{type_name}'"


def check_text(text: str, control_checked: bool) -> str | None:
    """Apply the REQ-039 string rules.

    Any surrogate code point is an error.  When ``control_checked`` is true
    (descriptions and string defaults), any Unicode category ``Cc`` character
    other than tab and newline is an error.
    """
    for index, char in enumerate(text):
        code = ord(char)
        if 0xD800 <= code <= 0xDFFF:
            return f"contains a surrogate code point (U+{code:04X}) at index {index}"
        if control_checked and char not in "\t\n" and unicodedata.category(char) == "Cc":
            return (
                f"contains a control character (U+{code:04X}) at index {index}; "
                "only tab and newline are allowed"
            )
    return None
