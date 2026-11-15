"""Assemble the eight generated files into a ``RenderedProject`` (T-009).

The seven project files come from ``render_project``; README.md comes from
``render_readme``.  Rendering is in memory only; nothing is written here.
"""

from __future__ import annotations

from pycli_scaffold import naming
from pycli_scaffold.model import RenderedProject, Spec
from pycli_scaffold.render_project import render_project_files
from pycli_scaffold.render_readme import render_readme


def render(spec: Spec) -> RenderedProject:
    """Return the project with the eight files in fixed order (README last)."""
    folder = naming.derive_tool(spec.tool.name).folder
    files = render_project_files(spec) + (("README.md", render_readme(spec)),)
    if len(files) != 8:
        raise AssertionError(f"expected 8 generated files, got {len(files)}")
    return RenderedProject(folder_name=folder, files=files)
