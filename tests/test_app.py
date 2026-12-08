from types import SimpleNamespace

import pytest

from voice_type.app import VoiceTypeWindow
from voice_type.config import AppConfig


class FakeTray:
    def __init__(self):
        self.messages = []

    def showMessage(self, title, message, *args):
        self.messages.append(message)


@pytest.mark.parametrize("enabled, expected", [
    (True, ["Đã chèn: Xin chào."]),
    (False, []),
])
def test_inserted_sentence_is_shown_in_tray_only_when_enabled(enabled, expected):
    inserted = []
    window = SimpleNamespace(
        config=AppConfig(show_recognized_in_tray=enabled),
        inserter=SimpleNamespace(insert=inserted.append),
        tray=FakeTray(),
    )

    VoiceTypeWindow._insert_sentence(window, "Xin chào.")

    assert inserted == ["Xin chào. "]
    assert window.tray.messages == expected


class FakeCloseEvent:
    def __init__(self):
        self.accepted = None

    def accept(self):
        self.accepted = True

    def ignore(self):
        self.accepted = False


@pytest.mark.parametrize("close_to_tray, accepted, hidden, quit_calls", [
    (True, False, True, 0),
    (False, True, False, 1),
])
def test_close_hides_to_tray_or_quits(
    monkeypatch, close_to_tray, accepted, hidden, quit_calls
):
    quits = []
    monkeypatch.setattr(
        "voice_type.app.QApplication.instance",
        lambda: SimpleNamespace(quit=lambda: quits.append(True)),
    )
    hides = []
    tray = FakeTray()
    tray.isVisible = lambda: True
    window = SimpleNamespace(
        config=AppConfig(close_to_tray=close_to_tray),
        tray=tray,
        hide=lambda: hides.append(True),
    )
    event = FakeCloseEvent()

    VoiceTypeWindow.closeEvent(window, event)

    assert event.accepted is accepted
    assert bool(hides) is hidden
    assert len(quits) == quit_calls


def test_app_icon_matches_exe_icon_file():
    from PySide6.QtGui import QGuiApplication, QIcon

    from voice_type.app import APP_ICON_PATH, app_icon

    application = QGuiApplication.instance() or QGuiApplication([])
    assert APP_ICON_PATH.is_file()
    icon = app_icon(QIcon())
    assert not icon.isNull()
    assert application is not None
