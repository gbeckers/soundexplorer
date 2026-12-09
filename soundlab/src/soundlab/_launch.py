"""Entry point of the ``soundlab`` command.

The windows need Qt (PySide6) and packages for YAML. This module
imports nothing but the standard library, so that the command started without
them can say what is missing instead of failing with a traceback.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from importlib import import_module

_GUI_MODULES = ("PySide6", "yaml", "ruamel")  # what the windows need

_MESSAGE = """\
{program} needs the Python module {module}, which is not installed.
soundlab installs it: install soundlab again, with its dependencies; see

    https://github.com/gbeckers/soundexplorer
"""


def lab(argv: Sequence[str] | None = None) -> int:
    """Run ``soundlab.lab.main``; explain a package that is missing."""
    argv = list(sys.argv if argv is None else argv)
    try:
        main = import_module("soundlab.lab").main
    except ModuleNotFoundError as e:
        missing = (e.name or "").partition(".")[0]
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
