"""Entry points of the ``sound-*`` commands.

The windows need Qt (PySide6) and packages for YAML. This module
imports nothing but the standard library, so that a command started without
them can say what is missing instead of failing with a traceback.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from importlib import import_module

from . import _GUI_MODULES

_MESSAGE = """\
{program} needs the Python module {module}, which is not installed.
soundexplorer installs it: install soundexplorer again, with its dependencies; see

    https://github.com/gbeckers/soundexplorer
"""


def run(module: str, argv: Sequence[str] | None = None) -> int:
    """Run ``main`` of ``soundexplorer.<module>``; explain a package that is missing."""
    argv = list(sys.argv if argv is None else argv)
    try:
        main = import_module(f"soundexplorer.{module}").main
    except ModuleNotFoundError as e:
        missing = (e.name or "").partition(".")[0]
        if missing not in _GUI_MODULES:
            raise
        program = argv[0].replace("\\", "/").rpartition("/")[2] if argv else ""
        if program in ("", "__main__.py"):
            program = "python -m soundexplorer"
        message = _MESSAGE.format(program=program, module=missing)
        # Started from a desktop launcher there may be no terminal to write to.
        if sys.stderr is not None:
            print(message, file=sys.stderr)
        return 1
    return main(argv)


def explorer(argv: Sequence[str] | None = None) -> int:
    return run("explorer", argv)


def inspector(argv: Sequence[str] | None = None) -> int:
    return run("inspector", argv)


def editor(argv: Sequence[str] | None = None) -> int:
    return run("editor", argv)


def browser(argv: Sequence[str] | None = None) -> int:
    return run("browser", argv)
