"""Run inside a generated environment (T-015).

Usage:
    python capture_inputs.py <package> <cli-argv as JSON list>
    python capture_inputs.py models <package>

In the first form the handler for the first CLI word is replaced by a
recorder, the Typer app is invoked in-process with ``CliRunner``, and the
recorded input objects are printed as JSON.  In the ``models`` form the
generated dataclasses are checked for construction rules.
"""

import dataclasses
import importlib
import json
import sys


def describe(obj):
    cls = type(obj)
    return {
        "type": cls.__name__,
        "fields": [f.name for f in dataclasses.fields(obj)],
        "values": {f.name: getattr(obj, f.name) for f in dataclasses.fields(obj)},
        "frozen": cls.__dataclass_params__.frozen,
        "has_post_init": hasattr(cls, "__post_init__"),
    }


def run_cli(package, argv):
    from typer.testing import CliRunner

    cli = importlib.import_module(f"{package}.cli")
    handlers = importlib.import_module(f"{package}.handlers")
    calls = []
    name = argv[0].replace("-", "_")

    def recorder(args):
        calls.append(args)

    setattr(handlers, name, recorder)
    result = CliRunner().invoke(cli.app, argv)
    return {
        "exit": result.exit_code,
        "output": result.output,
        "calls": [describe(c) for c in calls],
    }


def model_checks(package):
    models = importlib.import_module(f"{package}.models")
    results = {}
    copy_input = getattr(models, "CopyInput")
    try:
        copy_input("a", "b")
        results["positional_raises"] = False
    except TypeError:
        results["positional_raises"] = True
    try:
        copy_input(src=1, dst=None)
        results["wrong_type_raises"] = False
    except Exception:
        results["wrong_type_raises"] = True
    value = copy_input(src="a", dst="b")
    try:
        value.src = "z"
        results["frozen_assignment_raises"] = False
    except dataclasses.FrozenInstanceError:
        results["frozen_assignment_raises"] = True
    results["defaults"] = {"retries": value.retries, "overwrite": value.overwrite}
    results["post_init"] = hasattr(copy_input, "__post_init__")
    return results


def main(argv):
    if argv[1] == "models":
        print(json.dumps(model_checks(argv[2])))
        return 0
    print(json.dumps(run_cli(argv[1], json.loads(argv[2]))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
