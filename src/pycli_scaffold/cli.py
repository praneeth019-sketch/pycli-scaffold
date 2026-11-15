"""Scaffolder command line: argument parsing, pipeline wiring, exit codes (T-012).

Entry point: ``main(argv=None) -> int`` (console script ``pycli-scaffold``).

Pipeline (WF-1): load, then validate, then render, then write.  Nothing is
written unless every earlier step succeeded.  This module is the only place
that prints.  The message formats and exit codes follow DES-008 and REQ-021.

Exit codes::

    0    success
    1    spec or spec-file error (nothing written)
    2    usage error (argparse)
    3    output path already exists
    4    write failure
    5    internal error, or README missing for --readme
    129  SIGHUP
    130  SIGINT (KeyboardInterrupt)
    143  SIGTERM
"""

from __future__ import annotations

import argparse
import importlib.metadata as importlib_metadata
import os
import signal
import sys
import traceback
from pathlib import Path
from typing import Optional

from pycli_scaffold.loader import load
from pycli_scaffold.model import LoadResult, Spec, SpecError
from pycli_scaffold.render import render
from pycli_scaffold.validator import validate
from pycli_scaffold.writer import OutputExists, WriteFailed, write

EXIT_OK = 0
EXIT_SPEC_ERROR = 1
EXIT_USAGE = 2
EXIT_OUTPUT_EXISTS = 3
EXIT_WRITE_FAILED = 4
EXIT_INTERNAL = 5
EXIT_SIGINT = 130
EXIT_SIGTERM = 143
EXIT_SIGHUP = 129

_PACKAGE = "pycli-scaffold"
_SIGNAL_EXIT = {
    signal.SIGINT: EXIT_SIGINT,
    signal.SIGTERM: EXIT_SIGTERM,
    signal.SIGHUP: EXIT_SIGHUP,
}


class Interrupted(BaseException):
    """Raised by the SIGTERM and SIGHUP handlers.

    A ``BaseException`` so that ``except Exception`` blocks do not swallow it.
    """

    def __init__(self, signum: int):
        super().__init__(signum)
        self.signum = signum


def _signal_handler(signum, frame):
    raise Interrupted(signum)


def _read_umask() -> int:
    """Read the process umask; done before handlers are installed (A-P5)."""
    current = os.umask(0)
    os.umask(current)
    return current


def _install_handlers() -> dict:
    previous = {}
    for signum in (signal.SIGTERM, signal.SIGHUP):
        previous[signum] = signal.signal(signum, _signal_handler)
    return previous


def _restore_handlers(previous: dict) -> None:
    for signum, handler in previous.items():
        signal.signal(signum, handler if handler is not None else signal.SIG_DFL)


def _readme_payload() -> Optional[str]:
    """README body embedded in the installed package metadata (DES-006, DES-014)."""
    return importlib_metadata.metadata(_PACKAGE).get_payload()


def _print_readme() -> int:
    payload = _readme_payload()
    if not payload:
        print(f"{_PACKAGE}: README not available in this installation", file=sys.stderr)
        return EXIT_INTERNAL
    sys.stdout.buffer.write(payload.encode("utf-8"))
    sys.stdout.flush()
    return EXIT_OK


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=_PACKAGE, allow_abbrev=False)
    parser.add_argument("spec_path", nargs="?", metavar="SPEC_PATH", help="YAML spec file")
    parser.add_argument(
        "--readme",
        action="store_true",
        help="print the README of this installed version and exit",
    )
    return parser


def collect_errors(load_result: LoadResult) -> list[SpecError]:
    """YAML-level errors, in line order (DES-008 error order)."""
    return list(load_result.yaml_errors)


def _report(spec_path: Path, errors: list[SpecError]) -> int:
    for error in errors:
        if error.location:
            print(f"{spec_path}: {error.location}: {error.message}", file=sys.stderr)
        else:
            print(f"{spec_path}: {error.message}", file=sys.stderr)
    count = len(errors)
    print(f"{count} error(s); nothing written.", file=sys.stderr)
    return EXIT_SPEC_ERROR


def _pipeline(spec_path: Path, umask: int) -> int:
    load_result = load(spec_path)
    yaml_errors = collect_errors(load_result)
    if yaml_errors and (load_result.tree is None or not load_result.schema_allowed):
        return _report(spec_path, yaml_errors)

    outcome = validate(load_result.tree, load_result.tagged_nodes)
    if isinstance(outcome, list):
        errors = yaml_errors + list(outcome)
        return _report(spec_path, errors)
    if yaml_errors:
        return _report(spec_path, yaml_errors)

    spec: Spec = outcome
    project = render(spec)
    try:
        target = write(project, Path.cwd(), umask)
    except OutputExists as exc:
        print(
            f"output path './{Path(exc.path).name}' already exists; nothing written.",
            file=sys.stderr,
        )
        return EXIT_OUTPUT_EXISTS
    except WriteFailed as exc:
        message = f"cannot create project: {exc.operation}: {exc.reason}; nothing written."
        if exc.leftover:
            message += f" leftover temporary folder: {exc.leftover}"
        print(message, file=sys.stderr)
        return EXIT_WRITE_FAILED

    folder = project.folder_name
    print(f"Created ./{folder}")
    print("Next steps:")
    print(f"  cd {folder}")
    print("  uv sync")
    print(f"  uv run {folder} --help")
    return EXIT_OK


def _run(argv, umask: int) -> int:
    parser = _parser()
    args = parser.parse_args(argv)

    if args.readme and args.spec_path is not None:
        parser.error("--readme takes no SPEC_PATH")
    if not args.readme and args.spec_path is None:
        parser.error("SPEC_PATH is required (or use --readme)")
    if args.readme:
        return _print_readme()

    try:
        return _pipeline(Path(args.spec_path), umask)
    except (Interrupted, KeyboardInterrupt):
        raise
    except Exception as exc:  # noqa: BLE001 - internal defect, reported as exit 5
        print(f"internal error: {exc}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        return EXIT_INTERNAL


def main(argv=None) -> int:
    """Run the scaffolder. Returns the process exit code."""
    umask = _read_umask()
    previous = _install_handlers()
    try:
        return _run(argv, umask)
    except SystemExit as exc:  # argparse usage errors and -h
        return exc.code if isinstance(exc.code, int) else EXIT_USAGE
    except Interrupted as exc:
        print("interrupted; nothing written.", file=sys.stderr)
        return _SIGNAL_EXIT.get(exc.signum, EXIT_SIGINT)
    except KeyboardInterrupt:
        print("interrupted; nothing written.", file=sys.stderr)
        return EXIT_SIGINT
    finally:
        _restore_handlers(previous)


if __name__ == "__main__":
    sys.exit(main())
