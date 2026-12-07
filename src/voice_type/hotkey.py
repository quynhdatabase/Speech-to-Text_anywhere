"""Convert a Qt key sequence such as "Ctrl+Alt+Space" to pynput's hotkey format."""
from __future__ import annotations

DEFAULT_HOTKEY = "F8"

# Qt portable-text modifier names → pynput names. Qt's "Meta" is the Windows key.
_MODIFIERS = {
    "ctrl": "<ctrl>",
    "shift": "<shift>",
    "alt": "<alt>",
    "meta": "<cmd>",
}

# Keys that are safe to use alone: they do not type text.
_STANDALONE_KEYS = {
    "ins": "<insert>",
    "insert": "<insert>",
    "pause": "<pause>",
    "scrolllock": "<scroll_lock>",
    "print": "<print_screen>",
}

# Keys that need Ctrl, Alt or Win, because alone they are used while typing.
_NAMED_KEYS = {
    "space": "<space>",
    "tab": "<tab>",
    "return": "<enter>",
    "enter": "<enter>",
    "esc": "<esc>",
    "backspace": "<backspace>",
    "del": "<delete>",
    "delete": "<delete>",
    "home": "<home>",
    "end": "<end>",
    "pgup": "<page_up>",
    "pgdown": "<page_down>",
    "left": "<left>",
    "right": "<right>",
    "up": "<up>",
    "down": "<down>",
}


def _split_sequence(text: str) -> list[str]:
    # "Ctrl++" means Ctrl and the plus key.
    if text.endswith("++"):
        return [*text[:-2].split("+"), "+"] if text[:-2] else ["+"]
    return text.split("+")


def to_pynput_hotkey(sequence: str) -> str:
    """Return the pynput form of a Qt portable key sequence.

    Raises ValueError with a message for the user when the shortcut cannot be
    used as a global hotkey.
    """
    text = sequence.strip()
    if not text:
        raise ValueError("Chưa chọn phím tắt.")
    # Qt separates the steps of a multi-step sequence with ", ".
    if ", " in text:
        raise ValueError("Chỉ dùng một tổ hợp phím, không dùng chuỗi nhiều phím.")
    parts = [part.strip() for part in _split_sequence(text)]
    *modifier_names, key_name = parts
    modifiers = []
    for name in modifier_names:
        modifier = _MODIFIERS.get(name.lower())
        if modifier is None:
            raise ValueError(f"Phím bổ trợ không được hỗ trợ: {name}")
        modifiers.append(modifier)
    if not key_name or key_name.lower() in _MODIFIERS:
        raise ValueError("Cần thêm một phím chính, không chỉ Ctrl/Shift/Alt/Win.")

    lowered = key_name.lower()
    needs_modifier = True
    if lowered.startswith("f") and lowered[1:].isdigit() and 1 <= int(lowered[1:]) <= 24:
        key = f"<{lowered}>"
        needs_modifier = False
    elif lowered in _STANDALONE_KEYS:
        key = _STANDALONE_KEYS[lowered]
        needs_modifier = False
    elif lowered in _NAMED_KEYS:
        key = _NAMED_KEYS[lowered]
    elif len(key_name) == 1 and key_name.isprintable():
        key = lowered
    else:
        raise ValueError(f"Phím không được hỗ trợ làm phím tắt: {key_name}")

    # Shift alone still types text (Shift+A is "A"), so it does not count.
    if needs_modifier and not {"<ctrl>", "<alt>", "<cmd>"} & set(modifiers):
        raise ValueError(
            f"Phím {key_name} cần đi kèm Ctrl, Alt hoặc Win, "
            "nếu không sẽ bật/tắt nghe mỗi khi gõ phím đó."
        )
    return "+".join([*modifiers, key])
