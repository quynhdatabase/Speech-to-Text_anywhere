"""A small popup in the screen corner that fades out by itself."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

# How long the popup stays fully visible, then how long it takes to fade out.
VISIBLE_MS = 3000
FADE_MS = 700
SCREEN_MARGIN = 24


class ToastPopup(QWidget):
    """Shows a short message above other windows without taking the focus.

    The focus must stay in the app the user is dictating into, or the next
    sentence would be pasted into the popup's place instead.
    """

    def __init__(self, title: str, icon: QIcon | None = None) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        frame = QFrame(self)
        frame.setObjectName("toast")
        frame.setStyleSheet(
            "#toast { background: rgba(32, 32, 32, 235); border-radius: 10px; }"
            "QLabel { color: white; background: transparent; }"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)

        row = QHBoxLayout(frame)
        row.setContentsMargins(16, 12, 20, 12)
        row.setSpacing(12)
        self.icon_label = QLabel()
        if icon is not None and not icon.isNull():
            self.icon_label.setPixmap(icon.pixmap(32, 32))
            row.addWidget(self.icon_label, 0, Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("font-weight: bold;")
        self.message_label = QLabel()
        texts.addWidget(self.title_label)
        texts.addWidget(self.message_label)
        row.addLayout(texts)

        self._hold_timer = QTimer(self)
        self._hold_timer.setSingleShot(True)
        self._hold_timer.setInterval(VISIBLE_MS)
        self._hold_timer.timeout.connect(self._fade_out)

        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(FADE_MS)
        self._fade.setStartValue(1.0)
        self._fade.setEndValue(0.0)
        self._fade.setEasingCurve(QEasingCurve.Type.InQuad)
        self._fade.finished.connect(self.hide)

    def show_message(self, message: str) -> None:
        """Show the message, restarting the 3-second timer if already shown."""
        self._fade.stop()
        self.message_label.setText(message)
        self.adjustSize()
        self._move_to_corner()
        self.setWindowOpacity(1.0)
        self.show()
        self.raise_()
        self._hold_timer.start()

    def _fade_out(self) -> None:
        self._fade.start()

    def _move_to_corner(self) -> None:
        # Bottom-right of the screen with the mouse, above the taskbar.
        screen = QGuiApplication.screenAt(QCursor.pos())
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        self.move(
            area.right() - self.width() - SCREEN_MARGIN,
            area.bottom() - self.height() - SCREEN_MARGIN,
        )
