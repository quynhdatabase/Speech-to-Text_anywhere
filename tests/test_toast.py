from PySide6.QtCore import QThread, Qt

from voice_type.toast import ToastPopup


def test_toast_does_not_take_focus(qapp):
    popup = ToastPopup("VoiceType")
    flags = popup.windowFlags()
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert popup.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


def test_toast_shows_then_fades_out_after_three_seconds(qapp):
    popup = ToastPopup("VoiceType")
    assert popup._hold_timer.interval() == 3000

    popup.show_message("Đã dừng nghe")
    assert popup.isVisible()
    assert popup.message_label.text() == "Đã dừng nghe"
    assert popup._hold_timer.isActive()

    # Skip the 3-second wait: run the fade, which hides the popup at its end.
    popup._hold_timer.stop()
    popup._fade.setDuration(50)
    finished = []
    popup._fade.finished.connect(lambda: finished.append(True))
    popup._fade_out()
    for _ in range(100):
        if finished:
            break
        qapp.processEvents()
        QThread.msleep(10)
    assert finished
    assert not popup.isVisible()


def test_new_message_restarts_timer_and_cancels_fade(qapp):
    popup = ToastPopup("VoiceType")
    popup.show_message("Bắt đầu nghe")
    popup._fade_out()
    popup.show_message("Đã dừng nghe")
    assert popup._fade.state() == popup._fade.State.Stopped
    assert popup.windowOpacity() == 1.0
    assert popup._hold_timer.isActive()
    assert popup.message_label.text() == "Đã dừng nghe"
    popup.hide()
