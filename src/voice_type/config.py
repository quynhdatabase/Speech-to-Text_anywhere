from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from platformdirs import user_config_path, user_data_path

from .compute import COMPUTE_AUTO, is_valid_compute_choice
from .hotkey import DEFAULT_HOTKEY, to_pynput_hotkey

APP_NAME = "VoiceType"
MODEL_NAME = "vosk-model-vn-0.4"
MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"
SAMPLE_RATE = 16_000
PAUSE_SECONDS = 3.0
SILENCE_THRESHOLD = 550.0


VOSK_ENGINE = "vosk"


@dataclass(frozen=True)
class WhisperModelSpec:
    """A CTranslate2 Whisper model that faster-whisper can load."""

    label: str
    repo_id: str
    # Pinned commit, so a third-party repository cannot change silently.
    revision: str
    directory_name: str
    size_label: str


WHISPER_MODELS: dict[str, WhisperModelSpec] = {
    "faster-whisper": WhisperModelSpec(
        label="Faster-Whisper small",
        repo_id="Systran/faster-whisper-small",
        revision="536b0662742c02347bc0e980a01041f333bce120",
        directory_name="faster-whisper-small",
        size_label="480 MB",
    ),
    # PhoWhisper (VinAI, BSD-3-Clause) is Whisper fine-tuned on Vietnamese.
    # VinAI publishes PyTorch weights only; these are community conversions
    # to CTranslate2.
    "phowhisper-small": WhisperModelSpec(
        label="PhoWhisper small",
        repo_id="mad1999/pho-whisper-small-ct2",
        revision="9b086d1fca43d39efa2fde11f75b3968151d7d09",
        directory_name="phowhisper-small",
        size_label="480 MB",
    ),
    "phowhisper-medium": WhisperModelSpec(
        label="PhoWhisper medium",
        repo_id="mad1999/pho-whisper-medium-ct2",
        revision="9521a9d19f5481bd886e61539c60f6505e46c1de",
        directory_name="phowhisper-medium",
        size_label="1,5 GB",
    ),
}
MODEL_ENGINES = (VOSK_ENGINE, *WHISPER_MODELS)


def is_whisper_engine(engine: str) -> bool:
    return engine in WHISPER_MODELS


@dataclass
class AppConfig:
    pause_seconds: float = PAUSE_SECONDS
    silence_threshold: float = SILENCE_THRESHOLD
    input_device: int | None = None
    always_on_top: bool = False
    model_engine: str = "vosk"
    show_recognized_in_tray: bool = True
    # "auto", "cpu" or "cuda:<index>"; only Whisper models can use a GPU.
    compute_device: str = COMPUTE_AUTO
    hotkey_enabled: bool = True
    # Qt portable text, e.g. "F8" or "Ctrl+Alt+Space".
    hotkey: str = DEFAULT_HOTKEY
    # True: closing the window hides it to the tray; False: quits the app.
    close_to_tray: bool = True
    # Folder that holds the downloaded models; "" means default_models_root().
    models_dir: str = ""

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
        show_recognized_in_tray = data.get("show_recognized_in_tray", True)
        if not isinstance(show_recognized_in_tray, bool):
            raise ValueError(
                f"Tùy chọn hiện câu ở khay hệ thống không hợp lệ: {path}"
            )
        model_engine = data.get("model_engine", "vosk")
        if model_engine not in MODEL_ENGINES:
            model_engine = VOSK_ENGINE
        compute_device = data.get("compute_device", COMPUTE_AUTO)
        if not is_valid_compute_choice(compute_device):
            compute_device = COMPUTE_AUTO
        hotkey_enabled = data.get("hotkey_enabled", True)
        if not isinstance(hotkey_enabled, bool):
            raise ValueError(f"Tùy chọn bật phím tắt không hợp lệ: {path}")
        hotkey = data.get("hotkey", DEFAULT_HOTKEY)
        try:
            to_pynput_hotkey(hotkey if isinstance(hotkey, str) else "")
        except ValueError:
            hotkey = DEFAULT_HOTKEY
        close_to_tray = data.get("close_to_tray", True)
        if not isinstance(close_to_tray, bool):
            raise ValueError(f"Tùy chọn khi đóng cửa sổ không hợp lệ: {path}")
        models_dir = data.get("models_dir", "")
        if not isinstance(models_dir, str):
            models_dir = ""

        return cls(
            pause_seconds=min(max(pause_seconds, 1.0), 10.0),
            silence_threshold=min(max(silence_threshold, 50.0), 10_000.0),
            input_device=input_device,
            always_on_top=always_on_top,
            model_engine=model_engine,
            show_recognized_in_tray=show_recognized_in_tray,
            compute_device=compute_device,
            hotkey_enabled=hotkey_enabled,
            hotkey=hotkey,
            close_to_tray=close_to_tray,
            models_dir=models_dir.strip(),
        )

    def save(self) -> None:
        path = user_config_path(APP_NAME, appauthor=False) / "settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def default_models_root() -> Path:
    return user_data_path(APP_NAME, appauthor=False) / "models"


# The folder chosen in the app (AppConfig.models_dir); None for the default.
_models_root: Path | None = None


def set_models_root(path: str | Path | None) -> None:
    """Use ``path`` for all models from now on; empty or None for the default."""
    global _models_root
    _models_root = Path(path) if path else None


def models_root() -> Path:
    return _models_root or default_models_root()


def model_subfolders() -> tuple[str, ...]:
    """The subfolder of models_root() that each model is installed in."""
    return (MODEL_NAME, *(spec.directory_name for spec in WHISPER_MODELS.values()))


def model_directory() -> Path:
    return models_root() / MODEL_NAME


def faster_whisper_model_directory(engine: str = "faster-whisper") -> Path:
    return models_root() / WHISPER_MODELS[engine].directory_name
