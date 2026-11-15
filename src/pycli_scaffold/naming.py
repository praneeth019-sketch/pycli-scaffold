"""Naming contract: name grammar, reserved sets, shadow sets and derivations.

This module is a *pure* contract other tasks consume.  It hard-codes constants
that were measured offline across CPython 3.10-3.14; it never computes them at
run time.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = [
    "NAME_PATTERN",
    "STDLIB_SHADOW_NAMES",
    "DEPENDENCY_SHADOW_NAMES",
    "RESERVED_KEYWORDS_AND_IDENTIFIERS",
    "RESERVED_TYPE_NAMES",
    "RESERVED",
    "ToolNames",
    "check_name",
    "class_name",
    "cli_name",
    "derive_tool",
]


#: The accepted name grammar: lowercase ASCII words joined by single underscores.
NAME_PATTERN = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")


#: Union of ``sys.stdlib_module_names`` filtered to :data:`NAME_PATTERN` over
#: CPython 3.10, 3.11, 3.12, 3.13 and 3.14 (219 names).
STDLIB_SHADOW_NAMES = frozenset({
    "abc", "aifc", "annotationlib", "antigravity", "argparse", "array",
    "ast", "asynchat", "asyncio", "asyncore", "atexit", "audioop",
    "base64", "bdb", "binascii", "binhex", "bisect", "builtins",
    "bz2", "calendar", "cgi", "cgitb", "chunk", "cmath",
    "cmd", "code", "codecs", "codeop", "collections", "colorsys",
    "compileall", "compression", "concurrent", "configparser", "contextlib", "contextvars",
    "copy", "copyreg", "crypt", "csv", "ctypes", "curses",
    "dataclasses", "datetime", "dbm", "decimal", "difflib", "dis",
    "distutils", "doctest", "email", "encodings", "ensurepip", "enum",
    "errno", "faulthandler", "fcntl", "filecmp", "fileinput", "fnmatch",
    "fractions", "ftplib", "functools", "gc", "genericpath", "getopt",
    "getpass", "gettext", "glob", "graphlib", "grp", "gzip",
    "hashlib", "heapq", "hmac", "html", "http", "idlelib",
    "imaplib", "imghdr", "imp", "importlib", "inspect", "io",
    "ipaddress", "itertools", "json", "keyword", "lib2to3", "linecache",
    "locale", "logging", "lzma", "mailbox", "mailcap", "marshal",
    "math", "mimetypes", "mmap", "modulefinder", "msilib", "msvcrt",
    "multiprocessing", "netrc", "nis", "nntplib", "nt", "ntpath",
    "nturl2path", "numbers", "opcode", "operator", "optparse", "os",
    "ossaudiodev", "pathlib", "pdb", "pickle", "pickletools", "pipes",
    "pkgutil", "platform", "plistlib", "poplib", "posix", "posixpath",
    "pprint", "profile", "pstats", "pty", "pwd", "py_compile",
    "pyclbr", "pydoc", "pydoc_data", "pyexpat", "queue", "quopri",
    "random", "re", "readline", "reprlib", "resource", "rlcompleter",
    "runpy", "sched", "secrets", "select", "selectors", "shelve",
    "shlex", "shutil", "signal", "site", "smtpd", "smtplib",
    "sndhdr", "socket", "socketserver", "spwd", "sqlite3", "sre_compile",
    "sre_constants", "sre_parse", "ssl", "stat", "statistics", "string",
    "stringprep", "struct", "subprocess", "sunau", "symtable", "sys",
    "sysconfig", "syslog", "tabnanny", "tarfile", "telnetlib", "tempfile",
    "termios", "textwrap", "this", "threading", "time", "timeit",
    "tkinter", "token", "tokenize", "tomllib", "trace", "traceback",
    "tracemalloc", "tty", "turtle", "turtledemo", "types", "typing",
    "unicodedata", "unittest", "urllib", "uu", "uuid", "venv",
    "warnings", "wave", "weakref", "webbrowser", "winreg", "winsound",
    "wsgiref", "xdrlib", "xml", "xmlrpc", "zipapp", "zipfile",
    "zipimport", "zlib", "zoneinfo",
})


#: Modules imported by the generated project's own dependencies.
DEPENDENCY_SHADOW_NAMES = frozenset({
    "annotated_doc",
    "annotated_types",
    "exceptiongroup",
    "iniconfig",
    "markdown_it",
    "mdurl",
    "packaging",
    "pluggy",
    "py",
    "pydantic",
    "pydantic_core",
    "pygments",
    "pytest",
    "rich",
    "shellingham",
    "tomli",
    "typer",
    "typing_extensions",
    "typing_inspection",
})


#: Set A: Python keywords (3.10-3.14 union, 35 entries) plus identifiers that
#: are meaningful to the generated project's shape.
RESERVED_KEYWORDS_AND_IDENTIFIERS = frozenset({
    # Python keywords (identical across 3.10-3.14).
    "False", "None", "True", "and", "as", "assert", "async", "await",
    "break", "class", "continue", "def", "del", "elif", "else", "except",
    "finally", "for", "from", "global", "if", "import", "in", "is",
    "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try",
    "while", "with", "yield",
    # Project-meaningful identifiers.
    "help", "self", "app", "main", "args", "typer", "models", "handlers",
    "dataclass", "os", "cli",
})


#: Set B: builtin type names that clash with generated argument type annotations.
RESERVED_TYPE_NAMES = frozenset({"str", "int", "float", "bool"})


#: The full reserved set: set A union set B.
RESERVED = RESERVED_KEYWORDS_AND_IDENTIFIERS | RESERVED_TYPE_NAMES


@dataclass(frozen=True)
class ToolNames:
    """Derived names for a tool.

    ``folder`` and ``script`` use the dashed form; ``package`` uses the
    underscore form.
    """

    folder: str
    script: str
    package: str


def check_name(name: str, kind: str) -> str | None:
    """Validate *name* for the given *kind*.

    *kind* is one of ``"tool"``, ``"command"`` or ``"argument"``.  Returns the
    reason string for the first failing check, or ``None`` when *name* is valid.

    The checks run in this order:

    1. grammar;
    2. reserved set A (keywords and identifiers);
    3. reserved set B (builtin type names) -- commands and arguments only;
    4. shadow sets (underscore form of the name) -- tools only, stdlib first
       then dependencies.
    """
    if not NAME_PATTERN.match(name):
        return (
            f"'{name}' does not match the required name grammar "
            r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$"
        )

    if name in RESERVED_KEYWORDS_AND_IDENTIFIERS:
        return f"'{name}' is a reserved keyword or identifier"

    if kind in ("command", "argument") and name in RESERVED_TYPE_NAMES:
        return f"'{name}' is a reserved type name"

    if kind == "tool":
        if name in STDLIB_SHADOW_NAMES:
            return (
                f"'{name}' is a Python standard-library module name; "
                "the generated package would be shadowed"
            )
        if name in DEPENDENCY_SHADOW_NAMES:
            return (
                f"'{name}' is imported by the generated project's "
                f"dependencies ({name})"
            )

    return None


def class_name(command_name: str) -> str:
    """Return the input-model class name for *command_name*.

    Each underscore-separated segment is capitalized and ``Input`` is appended;
    both ``a_1`` and ``a1`` become ``A1Input``.
    """
    return "".join(segment.capitalize() for segment in command_name.split("_")) + "Input"


def cli_name(name: str) -> str:
    """Return the CLI spelling of *name* (underscores become dashes)."""
    return name.replace("_", "-")


def derive_tool(tool_name: str) -> ToolNames:
    """Derive the folder, script and package names for *tool_name*."""
    dashed = cli_name(tool_name)
    return ToolNames(folder=dashed, script=dashed, package=tool_name)
