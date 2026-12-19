"""Keep a temporary list of marks in the host application."""

import sys

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QComboBox, QMainWindow

from sound import Annotation
from soundexplorer.browser import BrowserPanel


class MarksWindow(QMainWindow):
    def __init__(self, path: str) -> None:
        super().__init__()
        self.setWindowTitle("Temporary marks — discarded on close")
        self.resize(1100, 700)
        self.browser = BrowserPanel(external_annotations=True)
        self.setCentralWidget(self.browser)
        self.marks: list[Annotation] = []
        self.choices = QComboBox()
        toolbar = self.addToolBar("Marks")
        add = toolbar.addAction("Add selection")
        toolbar.addWidget(self.choices)
        add.triggered.connect(self.add_mark)
        self.choices.activated.connect(self.choose_mark)
        self.browser.annotation_activated.connect(self.mark_clicked)
        view = self.browser.view
        add.setEnabled(False)
        view.changed.connect(lambda: add.setEnabled(view.selection is not None))
        self.browser.open(path)

    def add_mark(self) -> None:
        sound = self.browser.sound
        box = self.browser.view.selection
        if sound is None or box is None:
            return
        mark = Annotation.of(
            sound,
            box.start,
            box.stop,
            box.low,
            box.high,
            label=f"Mark {len(self.marks) + 1}",
        )
        self.marks.append(mark)
        self.browser.set_external_annotations(self.marks)
        self.choices.addItem(mark.label, mark.id)
        self.browser.view.clear_selection()
        self.browser.highlight_annotation(mark.id)
        self.mark_clicked(mark.id)

    def choose_mark(self, index: int) -> None:
        self.browser.highlight_annotation(self.marks[index].id)
        self.browser.select_annotation(index)
        self.browser.view.zoom_to_selection()

    def mark_clicked(self, annotation_id: str) -> None:
        self.choices.setCurrentIndex(self.choices.findData(annotation_id))

    def closeEvent(self, event: QCloseEvent) -> None:
        self.browser.release()
        super().closeEvent(event)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python examples/external_annotations.py recording.wav")
    app = QApplication(sys.argv)
    window = MarksWindow(sys.argv[1])
    window.show()
    sys.exit(app.exec())
