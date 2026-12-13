"""Launch the optional Soundlab desktop application."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from importlib import import_module

_GUI_MODULES = ("soundexplorer", "PySide6", "yaml")  # what the windows need

_MESSAGE = """\
{program} needs the optional Soundlab GUI. Missing module: {module}.
Install the desktop application with

    python -m pip install "soundlab[gui] @ git+https://github.com/gbeckers/soundexplorer#subdirectory=soundlab"
"""


def lab(argv: Sequence[str] | None = None) -> int:
    """Run ``soundlab.lab.main``; explain a package that is missing."""
    argv = list(sys.argv if argv is None else argv)
    try:
        main = import_module("soundlab.lab").main
    except ModuleNotFoundError as e:
        missing = e.name
        if missing not in _GUI_MODULES:
            raise
        program = argv[0].replace("\\", "/").rpartition("/")[2] if argv else ""
        if program in ("", "__main__.py"):
            program = "python -m soundlab"
        message = _MESSAGE.format(program=program, module=missing)
        # Started from a desktop launcher there may be no terminal to write to.
        if sys.stderr is not None:
            print(message, file=sys.stderr)
        return 1
    return main(argv)
