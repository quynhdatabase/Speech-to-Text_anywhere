from __future__ import annotations


class SilenceGate:
    def __init__(self, pause_seconds: float, threshold: float) -> None:
        self.pause_seconds = pause_seconds
        self.threshold = threshold
        self.last_voice_at: float | None = None

    def observe(self, rms: float, now: float) -> bool:
        if rms >= self.threshold:
            self.last_voice_at = now
            return False
        return (
            self.last_voice_at is not None
            and now - self.last_voice_at >= self.pause_seconds
        )

    def reset(self) -> None:
        self.last_voice_at = None
