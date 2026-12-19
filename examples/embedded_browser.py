"""Run with python examples/embedded_browser.py recording.wav [another.wav ...]."""

import sys
from pathlib import Path

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QComboBox, QMainWindow, QPushButton

from soundexplorer.browser import BrowserPanel


class ReviewWindow(QMainWindow):
    """Choose a recording and inspect selections in a shared browser."""

    def __init__(self, paths: list[Path]) -> None:
        super().__init__()
        self.resize(1100, 700)
        self.browser = BrowserPanel("Choose a recording")
        self.setCentralWidget(self.browser)

        toolbar = self.addToolBar("Recordings")
        files = QComboBox()
        files.addItems([str(path) for path in paths])
        toolbar.addWidget(files)
        toolbar.addAction(self.browser.play_action)
        toolbar.addAction(self.browser.stop_action)

        view = self.browser.view
        zoom = QPushButton("Zoom to selection")
        zoom.clicked.connect(lambda: view.zoom_to_selection(band=True))
        self.browser.add_below_view(zoom)

        def update_zoom() -> None:
            zoom.setEnabled(view.selection is not None)

        view.changed.connect(update_zoom)
        update_zoom()
        files.currentTextChanged.connect(self.browser.open)
        if paths:
            self.browser.open(paths[0])

    def closeEvent(self, event: QCloseEvent) -> None:
        self.browser.release()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ReviewWindow([Path(arg) for arg in sys.argv[1:]])
    window.show()
    sys.exit(app.exec())
