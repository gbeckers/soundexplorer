"""The lab: its tools on the windows of the explorer, and its command."""

import subprocess
import sys

import numpy as np
import pytest

pytest.importorskip("PySide6")
pytest.importorskip("yaml")
pytest.importorskip("soundexplorer")

from PySide6.QtWidgets import QApplication

from sound import Annotation, AnnotationFile, read_annotation_file
from soundexplorer.browser import BrowserWindow
from soundexplorer.explorer import _BROWSER_TAB
from soundlab import SnapSettings, snap_settings, with_snap_settings
from soundlab.lab import LabBrowserWindow, LabWindow
from soundlab.tools import LabTools

RATE = 48000


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def wav(make_wav):
    rng = np.random.default_rng(5)
    return make_wav(
        "rec.wav",
        (0.001 * rng.standard_normal((RATE, 1))).astype("float32"),
        RATE,
        bits=32,
        floating=True,
    )


def test_the_explorer_does_not_need_the_lab():
    code = (
        "import sys, soundexplorer.explorer, soundexplorer.browser; "
        "print(sorted(m for m in sys.modules if m.split('.')[0] == 'soundlab'))"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert done.stdout.strip() == "[]"


def test_the_browser_of_the_lab_has_its_tools(app, wav):
    window = LabBrowserWindow(wav)
    window.show()
    app.processEvents()
    tools, panel = window.tools, window.panel
    assert isinstance(tools, LabTools) and tools.panel is panel
    assert window.windowTitle() == "rec.wav — Sound Lab"
    texts = [a.text() for a in window.annotate_menu.actions() if a.text()]
    assert texts[0] == "Annotation &mode" and texts[-2:] == ["&Undo", "&Redo"]
    assert "Pre&view split" in texts and "&Annotate selection…" in texts
    # The strip is under the picture and the form in the settings panel.
    tools.annotator.set_active(True)
    panel.settings_action.setChecked(True)
    app.processEvents()
    assert tools.annotator.strip_area.isVisible() and tools.form.isVisible()
    assert panel.status.text().startswith("Annotating songs")
    tools.annotator.set_active(False)
    assert panel.status.text().startswith("Annotation mode ended")
    window.close()


def test_tools_take_what_the_panel_already_shows(app, wav):
    """Put on a panel after a recording was opened in it, as a window does."""
    own = SnapSettings(threshold_db=9, hop=32)
    file = wav.with_name("rec.wav.annot.json")
    with_snap_settings(AnnotationFile((Annotation(0, 10),)), own, level="song").write(
        file
    )
    window = BrowserWindow(wav)
    assert snap_settings(window.panel.annotation_document, level="song") == own
    tools = LabTools(window.panel)
    assert tools.own == own == tools.settings == tools.form.settings()
    # Settings of the recording go through the panel into its file.
    told = []
    tools.snap_changed.connect(lambda: told.append(tools.settings))
    assert tools.set_own(SnapSettings(dip_db=6))
    assert told == [SnapSettings(dip_db=6)]
    assert snap_settings(read_annotation_file(file), level="song") == SnapSettings(
        dip_db=6
    )
    assert tools.set_own(None) and tools.settings == tools.defaults
    assert snap_settings(read_annotation_file(file), level="song") is None
    window.close()


def test_the_lab_is_the_explorer_with_its_tools(app, wav):
    window = LabWindow(wav)
    window.show()
    window.finish_scan()
    app.processEvents()
    assert window.windowTitle().endswith("— Sound Lab")
    assert window.tools.panel is window.browser
    window.tabs.setCurrentIndex(_BROWSER_TAB)
    app.processEvents()
    assert window.browser.sound is not None
    texts = [a.text() for a in window.annotate_menu.actions() if a.text()]
    assert texts[0] == "Annotation &mode" and texts[-2:] == ["&Undo", "&Redo"]
    window.tools.annotator.set_active(True)
    assert window.browser.status.text().startswith("Annotating songs")
    window.close()
