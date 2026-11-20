from __future__ import annotations

import numpy as np


class StreamingResampler:
    def __init__(self, source_rate: int, target_rate: int) -> None:
        if source_rate <= 0 or target_rate <= 0:
            raise ValueError("Tần số lấy mẫu phải lớn hơn 0.")
        self.source_rate = source_rate
        self.target_rate = target_rate
        self._step = source_rate / target_rate
        self._buffer = np.empty(0, dtype=np.int16)
        self._next_position = 0.0

    def process(self, audio: bytes) -> bytes:
        samples = np.frombuffer(audio, dtype=np.int16)
        if samples.size == 0:
            return b""
        if self.source_rate == self.target_rate:
            return audio

        self._buffer = np.concatenate((self._buffer, samples))
        return self._resample(final=False)

    def flush(self) -> bytes:
        if self.source_rate == self.target_rate or self._buffer.size == 0:
            return b""
        return self._resample(final=True)

    def _resample(self, final: bool) -> bytes:
        if final:
            positions = np.arange(
                self._next_position,
                self._buffer.size,
                self._step,
                dtype=np.float64,
            )
        else:
            positions = np.arange(
                self._next_position,
                self._buffer.size - 1,
                self._step,
                dtype=np.float64,
            )

        if positions.size:
            left = positions.astype(np.intp)
            right = np.minimum(left + 1, self._buffer.size - 1)
            fraction = positions - left
            values = (
                self._buffer[left].astype(np.float64) * (1.0 - fraction)
                + self._buffer[right].astype(np.float64) * fraction
            )
            output = np.clip(np.rint(values), -32768, 32767).astype(np.int16)
        else:
            output = np.empty(0, dtype=np.int16)

        if final:
            self._buffer = np.empty(0, dtype=np.int16)
            self._next_position = 0.0
        else:
            self._next_position += positions.size * self._step
            consumed = min(int(self._next_position), self._buffer.size)
            if consumed:
                self._buffer = self._buffer[consumed:].copy()
                self._next_position -= consumed

        return output.tobytes()
