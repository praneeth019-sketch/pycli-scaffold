"""Encoders: the only path from spec text to generated text.

Every function here turns arbitrary spec-derived text into a form that is safe
to embed in generated Python source, TOML documents or Markdown output.  No
function in this module uses ``repr`` for string output, so the results are
stable across Python versions.
"""

from __future__ import annotations

import re

__all__ = [
    "one_line",
    "py_str",
    "py_default",
    "toml_str",
    "md_text",
    "md_cell",
]

_WS_RUN = re.compile(r"\s+")


def _escape_char(ch: str) -> str:
    """Return the ``\\xNN``/``\\uNNNN`` escape for a code point."""
    cp = ord(ch)
    if cp <= 0xFF:
        return "\\x%02x" % cp
    return "\\u%04x" % cp


def _needs_escape(ch: str) -> bool:
    cp = ord(ch)
    if cp <= 0x1F or cp == 0x7F:
        return True
    if 0x80 <= cp <= 0x9F:  # C1 controls
        return True
    if cp in (0x2028, 0x2029):  # line/paragraph separator
        return True
    if 0x202A <= cp <= 0x202E:  # bidi embedding/override
        return True
    if 0x2066 <= cp <= 0x2069:  # bidi isolate
        return True
    if 0xD800 <= cp <= 0xDFFF:  # lone surrogates
        return True
    return False


# Short escapes used by the Python literal encoder.
_SHORT_PY_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
}


def one_line(text: str) -> str:
    """Collapse every run of whitespace to a single space and strip the ends."""
    return _WS_RUN.sub(" ", text).strip()


def py_str(text: str) -> str:
    """Encode ``text`` as a double-quoted Python string literal.

    Backslash, double-quote, ``\\n``, ``\\r``, ``\\t``, C0 controls, DEL, C1
    controls, U+2028/U+2029, bidi controls and surrogates are escaped; every
    other character (including non-ASCII letters and emoji) is written as-is.
    """
    out = ['"']
    for ch in text:
        short = _SHORT_PY_ESCAPES.get(ch)
        if short is not None:
            out.append(short)
        elif _needs_escape(ch):
            out.append(_escape_char(ch))
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def py_default(kind: str, value) -> str:
    """Render a spec default value as generated Python source text."""
    if kind == "str":
        return py_str(value)
    if kind == "int":
        return str(value)
    if kind == "float":
        # The only place ``repr`` is permitted: shortest round-trip float form.
        return repr(float(value))
    raise ValueError("unknown default kind: %r" % (kind,))


# Short escapes used by the TOML basic-string encoder.
_SHORT_TOML_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
}


def toml_str(text: str) -> str:
    """Encode ``text`` as a TOML basic string.

    Backslash, double-quote and every control character below 0x20 or equal to
    0x7F are escaped as ``\\uXXXX``.
    """
    out = ['"']
    for ch in text:
        short = _SHORT_TOML_ESCAPES.get(ch)
        if short is not None:
            out.append(short)
        else:
            cp = ord(ch)
            if cp < 0x20 or cp == 0x7F:
                out.append("\\u%04X" % cp)
            else:
                out.append(ch)
    out.append('"')
    return "".join(out)


def md_text(text: str) -> str:
    """Backslash-escape every ASCII punctuation character in ``text``."""
    out = []
    for ch in text:
        cp = ord(ch)
        if ch.isascii() and (
            33 <= cp <= 47 or 58 <= cp <= 64 or 91 <= cp <= 96 or 123 <= cp <= 126
        ):
            out.append("\\")
        out.append(ch)
    return "".join(out)


def md_cell(text: str) -> str:
    """Encode ``text`` for use inside a Markdown table cell."""
    return md_text(one_line(text))
