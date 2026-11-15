import importlib.metadata

import pycli_scaffold


def test_package_imports():
    assert pycli_scaffold is not None


def test_requires_python():
    assert importlib.metadata.metadata("pycli-scaffold")["Requires-Python"] == ">=3.10"
