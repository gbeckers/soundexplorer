"""Run one suite against installed wheels in an isolated Python process."""

import argparse
import subprocess
import sys
from importlib import import_module, metadata, util
from pathlib import Path

import pytest


def check_wheel(name: str) -> None:
    """Verify that the imported package belongs to the installed distribution."""
    dist = metadata.distribution(name)
    expected = Path(dist.locate_file(f"{name}/__init__.py"))
    actual = Path(import_module(name).__file__)
    if not expected.is_file() or not actual.samefile(expected):
        raise SystemExit(f"Expected installed {name} at {expected}, imported {actual}")
    print(f"{name} {dist.version} from {actual}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", choices=["soundlab", "soundexplorer"])
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    check_wheel("sound")
    check_wheel("soundlab")
    if args.headless:
        for name in ("PySide6", "soundexplorer"):
            if util.find_spec(name) is not None:
                raise SystemExit(f"Unexpected desktop dependency {name}")
    else:
        check_wheel("soundexplorer")
        # Fail here if a native library is missing. GUI tests use importorskip.
        desktop_modules = ("PySide6.QtWidgets", "PySide6.QtMultimedia")
        for name in desktop_modules:
            try:
                import_module(name)
            except ImportError:
                # Report all unresolved dependencies of the desktop modules
                # together, even if the first import failed.
                if sys.platform == "linux":
                    for module in desktop_modules:
                        spec = util.find_spec(module)
                        if spec and spec.origin:
                            print(f"Dependencies of {module}", flush=True)
                            subprocess.run(["ldd", spec.origin], check=False)
                raise

    # Both pyprojects add src for local development. Keep it off sys.path
    # during CI, including when a module is missing from the wheel.
    return pytest.main(["-o", "pythonpath=", "-q", "-rs", f"{args.package}/tests"])


if __name__ == "__main__":
    raise SystemExit(main())
