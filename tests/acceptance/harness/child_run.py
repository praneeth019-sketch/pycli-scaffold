"""Child process for the interrupt and internal-error acceptance tests (T-018).

Usage: python child_run.py <mode> <spec path>

Modes (each applies one fault by monkeypatching in this process only):
  render-raises         render() raises RuntimeError("boom")          -> exit 5
  block-in-write        the first file is written, then the process prints
                        READY and sleeps until a signal arrives      -> 130/143/129
  signal-after-commit   the real rename runs, then the process sends itself
                        SIGTERM while signals are blocked            -> exit 0
"""

import os
import signal
import sys
import time

from pycli_scaffold import cli, writer


def main() -> int:
    mode, spec = sys.argv[1], sys.argv[2]
    if mode == "render-raises":
        def boom(_spec):
            raise RuntimeError("boom")

        cli.render = boom
    elif mode == "block-in-write":
        real_write = writer._write_file
        state = {"first": True}

        def blocking_write(path, data):
            real_write(path, data)
            if state["first"]:
                state["first"] = False
                print("READY", flush=True)
                time.sleep(60)

        writer._write_file = blocking_write
    elif mode == "signal-after-commit":
        real_rename = os.rename

        def rename_then_signal(src, dst):
            real_rename(src, dst)
            os.kill(os.getpid(), signal.SIGTERM)

        os.rename = rename_then_signal
    else:
        raise SystemExit(f"unknown mode {mode}")
    return cli.main([spec])


if __name__ == "__main__":
    sys.exit(main())
