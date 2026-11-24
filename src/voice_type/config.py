from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from platformdirs import user_config_path, user_data_path

APP_NAME = "VoiceType"
MODEL_NAME = "vosk-model-vn-0.4"
MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"
FASTER_WHISPER_MODEL_NAME = "Systran/faster-whisper-small"
FASTER_WHISPER_MODEL_ID = "small"
SAMPLE_RATE = 16_000
PAUSE_SECONDS = 3.0
SILENCE_THRESHOLD = 550.0


@dataclass
class AppConfig:
    pause_seconds: float = PAUSE_SECONDS
    silence_threshold: float = SILENCE_THRESHOLD
    input_device: int | None = None
    always_on_top: bool = False
    model_engine: str = "vosk"

    @classmethod
    def load(cls) -> AppConfig:
        path = user_config_path(APP_NAME, appauthor=False) / "settings.json"
        if not path.exists():
            return cls()

        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Tệp cấu hình không hợp lệ: {path}")
        pause_seconds = float(data.get("pause_seconds", PAUSE_SECONDS))
        silence_threshold = float(data.get("silence_threshold", SILENCE_THRESHOLD))
        device = data.get("input_device")
        input_device = None if device is None else int(device)
        always_on_top = data.get("always_on_top", False)
        if not isinstance(always_on_top, bool):
            raise ValueError(f"Tùy chọn luôn nổi trong cấu hình không hợp lệ: {path}")
        model_engine = data.get("model_engine", "vosk")
        if model_engine not in ("vosk", "faster-whisper"):
            model_engine = "vosk"

        return cls(
            pause_seconds=min(max(pause_seconds, 1.0), 10.0),
            silence_threshold=min(max(silence_threshold, 50.0), 10_000.0),
            input_device=input_device,
            always_on_top=always_on_top,
            model_engine=model_engine,
        )

    def save(self) -> None:
        path = user_config_path(APP_NAME, appauthor=False) / "settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def model_directory() -> Path:
    return user_data_path(APP_NAME, appauthor=False) / "models" / MODEL_NAME


def faster_whisper_model_directory() -> Path:
    return user_data_path(APP_NAME, appauthor=False) / "models" / "faster-whisper-small"
