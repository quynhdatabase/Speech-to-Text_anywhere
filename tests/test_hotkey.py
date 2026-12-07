import pytest
from pynput import keyboard

from voice_type.hotkey import DEFAULT_HOTKEY, to_pynput_hotkey


@pytest.mark.parametrize(
    ("sequence", "expected"),
    [
        ("F8", "<f8>"),
        ("Ctrl+Alt+Space", "<ctrl>+<alt>+<space>"),
        ("Ctrl+Shift+V", "<ctrl>+<shift>+v"),
        ("Meta+H", "<cmd>+h"),
        ("Alt+F12", "<alt>+<f12>"),
        ("Pause", "<pause>"),
        ("Ins", "<insert>"),
        ("Ctrl+PgDown", "<ctrl>+<page_down>"),
        ("Ctrl++", "<ctrl>++"),
    ],
)
def test_qt_sequences_convert_to_valid_pynput_hotkeys(sequence, expected):
    assert to_pynput_hotkey(sequence) == expected
    keyboard.HotKey.parse(expected)


@pytest.mark.parametrize(
    "sequence",
    ["", "A", "Shift+A", "Space", "Shift+Space", "Ctrl", "Ctrl+Shift",
     "Ctrl+A, Ctrl+B", "Hyper+A", "Media Play"],
)
def test_unusable_sequences_are_rejected(sequence):
    with pytest.raises(ValueError):
        to_pynput_hotkey(sequence)


def test_default_hotkey_is_f8():
    assert to_pynput_hotkey(DEFAULT_HOTKEY) == "<f8>"
