from __future__ import annotations

import re
from collections.abc import Iterable


def join_segments(segments: Iterable[str]) -> str:
    return re.sub(r"\s+", " ", " ".join(part.strip() for part in segments if part.strip())).strip()


def format_sentence(text: str) -> str:
    sentence = re.sub(r"\s+", " ", text).strip()
    if not sentence:
        return ""
    if sentence[-1] not in ".!?…":
        sentence += "."
    return sentence[0].upper() + sentence[1:]
