"""Run ``pycli-scaffold --readme`` under an audit hook (T-022, AC-035).

Usage: python audit_readme.py <events file>

Writes every ``open`` audit event (path or fd) to the events file, one per
line, then exits with the code returned by the CLI.
"""

import sys


def main() -> int:
    events_path = sys.argv[1]
    opened = []

    def hook(event, args):
        if event == "open":
            opened.append(repr(args[0]))

    sys.addaudithook(hook)
    from pycli_scaffold import cli

    code = cli.main(["--readme"])
    with open(events_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(opened))
    return code


if __name__ == "__main__":
    sys.exit(main())
