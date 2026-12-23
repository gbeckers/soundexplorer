"""Independently folding groups of controls in the browser sidebar."""

from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QSizePolicy, QToolButton, QVBoxLayout, QWidget


class _Heading(QToolButton):
    def event(self, event: QEvent) -> bool:
        # Space normally plays audio in the browser. When tabbing through
        # headings, let the button handle it like any other toggle.
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and isinstance(event, QKeyEvent)
            and event.key() == Qt.Key.Key_Space
            and not event.modifiers()
        ):
            event.accept()
            return True
        return super().event(event)


class SettingsSection(QWidget):
    """A keyboard-accessible heading and a collapsible content widget."""

    def __init__(self, title: str, content: QWidget, *, expanded: bool = True):
        super().__init__()
        self._default = expanded
        self._store: QSettings | None = None
        self._key = ""
        self.content = content
        self.button = button = _Heading()
        button.setText(title)
        button.setAutoRaise(True)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        button.setCheckable(True)
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        font = button.font()
        font.setBold(True)
        button.setFont(font)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(button)
        layout.addWidget(content)
        button.setChecked(expanded)
        self._toggle(expanded)
        button.toggled.connect(self._toggle)

    def setTitle(self, title: str) -> None:
        """Change the heading without disturbing the controls."""
        self.button.setText(title)

    def setExpanded(self, expanded: bool) -> None:
        """Show or hide the controls as a group."""
        self.button.setChecked(expanded)

    def isExpanded(self) -> bool:
        """Whether the section is unfolded, even if the panel is hidden."""
        return self.button.isChecked()

    def _toggle(self, expanded: bool) -> None:
        self.button.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.content.setVisible(expanded)
        if self._store is not None:
            self._store.setValue(self._key, expanded)

    def restore(self, store: QSettings, key: str) -> None:
        """Read and subsequently remember expansion under a stable layout key."""
        self._store = None
        self._key = key
        self.setExpanded(bool(store.value(key, self._default, type=bool)))
        self._store = store
