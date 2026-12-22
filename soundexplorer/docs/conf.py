"""Sphinx configuration for soundexplorer."""

from importlib import metadata

project = "soundexplorer"
author = "Gabriël Beckers"
copyright = "2026, Gabriël Beckers"
try:
    release = metadata.version(project)
except metadata.PackageNotFoundError:
    release = ""
version = release

extensions = [
    "myst_parser",  # pages are written in Markdown
    "sphinx.ext.autodoc",  # the reference is made from the docstrings
    "sphinx.ext.napoleon",  # which are in NumPy style
    "sphinx.ext.intersphinx",
    "sphinx.ext.viewcode",
]

exclude_patterns = ["_build"]

# Markdown: headings can be linked to, `[text](#a-heading)`.
myst_heading_anchors = 3
myst_enable_extensions = ["colon_fence"]

autodoc_member_order = "bysource"
autodoc_typehints = "description"
autodoc_typehints_description_target = "documented"
autoclass_content = "class"
napoleon_google_docstring = False

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "numpy": ("https://numpy.org/doc/stable", None),
}

html_theme = "furo"
html_title = f"{project} {release}".strip()
