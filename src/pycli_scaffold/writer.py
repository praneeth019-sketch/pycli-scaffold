"""Atomic target creation (T-011).

Implements TECHNICAL_DESIGN.md DES-007 steps 1 to 7.  The rendered project is
written into a temporary sibling folder created in ``cwd`` and renamed to its
final name in one step.  SIGINT, SIGTERM and SIGHUP are blocked around the
cleanup and the rename.  After a successful rename the signals stay blocked
(the run is committed); the CLI exits with them blocked.

Interface details:

* ``write`` takes ``umask`` as an argument.  The CLI reads it at startup,
  before handlers are installed (A-P5).
* Exceptions: ``OutputExists(path)`` and ``WriteFailed(operation, reason,
  leftover)``.  The CLI maps them to exit codes (T-012).
"""

from __future__ import annotations

import errno
import os
import shutil
import signal
import tempfile
from pathlib import Path

from pycli_scaffold.model import RenderedProject

_TEMP_PREFIX = ".pycli-scaffold-"
_BLOCKED_SIGNALS = {signal.SIGINT, signal.SIGTERM, signal.SIGHUP}
_EXISTS_ERRNOS = {errno.EEXIST, errno.ENOTEMPTY, errno.ENOTDIR, errno.EISDIR}


class OutputExists(Exception):
    """The target path already exists in some form (folder, file, symlink, other)."""

    def __init__(self, path: str):
        super().__init__(path)
        self.path = path


class WriteFailed(Exception):
    """A filesystem operation failed.

    ``leftover`` is set when cleanup itself failed and names the folder that
    remains on disk.
    """

    def __init__(self, operation: str, reason: str, leftover: str | None = None):
        super().__init__(f"{operation}: {reason}")
        self.operation = operation
        self.reason = reason
        self.leftover = leftover


def _reason(exc: OSError) -> str:
    return exc.strerror or str(exc)


def _write_file(path: Path, data: bytes) -> None:
    with open(path, "xb") as handle:
        handle.write(data)


def _make_temp(cwd: Path) -> str:
    try:
        return tempfile.mkdtemp(dir=cwd, prefix=_TEMP_PREFIX)
    except OSError as exc:
        raise WriteFailed("create temporary folder", _reason(exc)) from exc


def _cleanup(temp: str) -> None:
    """Remove the temporary folder with SIGINT, SIGTERM and SIGHUP blocked.

    The previous signal mask is restored afterwards.
    """
    old = signal.pthread_sigmask(signal.SIG_BLOCK, _BLOCKED_SIGNALS)
    try:
        if os.path.lexists(temp):
            shutil.rmtree(temp)
    except OSError as exc:
        raise WriteFailed("remove temporary folder", _reason(exc), leftover=temp) from exc
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, old)


def _fix_modes(root: str, umask: int) -> None:
    dir_mode = 0o777 & ~umask
    file_mode = 0o666 & ~umask
    os.chmod(root, dir_mode)
    for current, dirnames, filenames in os.walk(root):
        for name in dirnames:
            os.chmod(os.path.join(current, name), dir_mode)
        for name in filenames:
            os.chmod(os.path.join(current, name), file_mode)


def _write_tree(temp: str, project: RenderedProject) -> None:
    for relative, data in project.files:
        target = Path(temp, relative)
        try:
            os.makedirs(target.parent, exist_ok=True)
            _write_file(target, data)
        except OSError as exc:
            raise WriteFailed(f"write '{relative}'", _reason(exc)) from exc


def write(project: RenderedProject, cwd: Path, umask: int) -> Path:
    """Create ``cwd/<folder_name>`` with the rendered files, atomically.

    Returns the final target path.  On failure no target and no temporary
    folder is left behind (unless cleanup itself fails, see ``WriteFailed``).
    """
    cwd = Path(cwd)
    target = cwd / project.folder_name

    if os.path.lexists(target):
        raise OutputExists(str(target))

    temp = _make_temp(cwd)
    committed = False
    old_mask = None
    try:
        _write_tree(temp, project)
        _fix_modes(temp, umask)

        old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, _BLOCKED_SIGNALS)
        if os.path.lexists(target):
            raise OutputExists(str(target))
        try:
            os.rename(temp, target)
        except OSError as exc:
            if exc.errno in _EXISTS_ERRNOS:
                raise OutputExists(str(target)) from exc
            raise WriteFailed("rename into place", _reason(exc)) from exc
        committed = True
    except BaseException:
        # Covers OutputExists, WriteFailed, Interrupted, KeyboardInterrupt and
        # any other exception: remove the temporary folder, then re-raise.
        _cleanup(temp)
        raise
    finally:
        if not committed and old_mask is not None:
            signal.pthread_sigmask(signal.SIG_SETMASK, old_mask)
    return target
