"""The computational package and launcher must work without the GUI extra."""

import subprocess
import sys
from pathlib import Path

import pytest

from soundlab import _launch


def test_analysis_without_gui():
    # A fresh interpreter avoids Qt modules imported during GUI test collection.
    code = """
import sys
import numpy as np

class NoGui:
    def find_spec(self, fullname, path, target=None):
        if fullname.partition(".")[0] in {"PySide6", "soundexplorer"}:
            raise AssertionError(f"Unexpected GUI import: {fullname}")

sys.path.insert(0, sys.argv[1])
sys.meta_path.insert(0, NoGui())
import soundlab
from soundlab.features import spectral_entropy
from soundlab.representations import spectrogram
assert spectrogram(np.zeros(480), 48000).psd.shape == (1, 513, 1)
assert spectral_entropy([1, 1]) == 1

settings = soundlab.SnapSettings()
levels = soundlab.band_level(np.zeros(settings.window), None, None, window=settings.window)
assert levels.shape == (1,)
"""
    root = Path(_launch.__file__).resolve().parents[1]
    subprocess.run([sys.executable, "-c", code, str(root)], check=True)


@pytest.mark.parametrize("module", ["soundexplorer", "PySide6", "yaml"])
def test_missing_gui_dependency(module, monkeypatch, capsys):
    def missing(name):
        raise ModuleNotFoundError(name=module)

    monkeypatch.setattr(_launch, "import_module", missing)
    assert _launch.lab(["/usr/bin/soundlab"]) == 1
    message = capsys.readouterr().err
    assert module in message
    assert 'python -m pip install "soundlab[gui]"' in message


@pytest.mark.parametrize("module", ["elsewhere", "soundexplorer.missing"])
def test_unexpected_import_error_is_visible(module, monkeypatch):
    def broken(name):
        raise ModuleNotFoundError(name=module)

    monkeypatch.setattr(_launch, "import_module", broken)
    with pytest.raises(ModuleNotFoundError) as error:
        _launch.lab(["soundlab"])
    assert error.value.name == module
