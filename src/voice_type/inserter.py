from __future__ import annotations

import sys

import pyperclip
from pynput.keyboard import Controller, Key


class TextInserter:
    def __init__(self) -> None:
        self._keyboard = Controller()

    def insert(self, text: str) -> None:
        if not text:
            return

        pyperclip.copy(text)
        modifier = Key.cmd if sys.platform == "darwin" else Key.ctrl
        self._keyboard.press(modifier)
        try:
            self._keyboard.press("v")
            self._keyboard.release("v")
        finally:
            self._keyboard.release(modifier)
