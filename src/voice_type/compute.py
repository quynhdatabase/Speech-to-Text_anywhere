"""Choose where Whisper models run: CPU or an NVIDIA GPU (CUDA)."""
from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass

COMPUTE_AUTO = "auto"
COMPUTE_CPU = "cpu"
_CUDA_CHOICE = re.compile(r"cuda:(\d+)")

CPU_COMPUTE_TYPE = "int8"
GPU_COMPUTE_TYPE = "float16"


@dataclass(frozen=True)
class ComputeOption:
    key: str
    label: str


@dataclass(frozen=True)
class ComputeTarget:
    """Arguments for faster_whisper.WhisperModel, plus a label for the UI."""

    device: str
    device_index: int
    compute_type: str
    label: str


def is_valid_compute_choice(choice: object) -> bool:
    return isinstance(choice, str) and (
        choice in (COMPUTE_AUTO, COMPUTE_CPU) or _CUDA_CHOICE.fullmatch(choice) is not None
    )


def cuda_device_count() -> int:
    """Number of CUDA GPUs CTranslate2 can see (0 if none or no driver)."""
    try:
        import ctranslate2

        return int(ctranslate2.get_cuda_device_count())
    except Exception:
        return 0


def gpu_names() -> list[str]:
    """NVIDIA GPU names from nvidia-smi, or [] if it is not available."""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=5,
            # Do not flash a console window from the windowed exe.
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            if sys.platform == "win32"
            else 0,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def list_compute_options(
    device_count: int | None = None,
    names: list[str] | None = None,
) -> list[ComputeOption]:
    if device_count is None:
        device_count = cuda_device_count()
    if names is None:
        names = gpu_names() if device_count else []
    auto_label = (
        "Tự động — dùng GPU vì máy có GPU"
        if device_count
        else "Tự động — dùng CPU vì không thấy GPU"
    )
    options = [
        ComputeOption(COMPUTE_AUTO, auto_label),
        ComputeOption(COMPUTE_CPU, "CPU"),
    ]
    for index in range(device_count):
        name = names[index] if index < len(names) else "NVIDIA CUDA"
        options.append(ComputeOption(f"cuda:{index}", f"GPU {index}: {name}"))
    return options


def cpu_target() -> ComputeTarget:
    return ComputeTarget("cpu", 0, CPU_COMPUTE_TYPE, "CPU")


def resolve_compute(choice: str, device_count: int) -> ComputeTarget:
    """Turn a saved choice into a device; fall back to CPU if the GPU is gone."""
    if choice == COMPUTE_AUTO:
        index = 0 if device_count > 0 else None
    else:
        match = _CUDA_CHOICE.fullmatch(choice)
        index = int(match.group(1)) if match else None
        if index is not None and index >= device_count:
            index = None
    if index is None:
        return cpu_target()
    return ComputeTarget("cuda", index, GPU_COMPUTE_TYPE, f"GPU {index}")
