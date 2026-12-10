from __future__ import annotations

import os
import shutil
import stat
import tempfile
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath

from .config import (
    MODEL_NAME,
    MODEL_URL,
    WHISPER_MODELS,
    faster_whisper_model_directory,
    model_directory,
    model_subfolders,
)

ProgressCallback = Callable[[int, int | None], None]


def is_model_installed(path: Path | None = None) -> bool:
    directory = path or model_directory()
    graph_directory = directory / "graph"
    has_graph = (graph_directory / "HCLG.fst").is_file() or (
        (graph_directory / "HCLr.fst").is_file()
        and (graph_directory / "Gr.fst").is_file()
    )
    return (
        (directory / "am" / "final.mdl").is_file()
        and (directory / "conf" / "model.conf").is_file()
        and has_graph
    )


def is_faster_whisper_installed(
    path: Path | None = None,
    engine: str = "faster-whisper",
) -> bool:
    directory = path or faster_whisper_model_directory(engine)
    return (
        (directory / "model.bin").is_file()
        and (directory / "config.json").is_file()
        # Without tokenizer.json, faster-whisper fetches a tokenizer online.
        and (directory / "tokenizer.json").is_file()
    )


def _safe_destination(root: Path, member_name: str) -> Path:
    normalized_name = member_name.replace("\\", "/")
    member = PurePosixPath(normalized_name)
    if (
        not member.parts
        or member.is_absolute()
        or any(part in ("..", "") for part in member.parts)
    ):
        raise ValueError(f"Tên tệp không an toàn trong gói mô hình: {member_name}")
    if ":" in member.parts[0]:
        raise ValueError(f"Tên tệp không an toàn trong gói mô hình: {member_name}")

    destination = root.joinpath(*member.parts)
    if os.path.commonpath((str(root.resolve()), str(destination.resolve()))) != str(root.resolve()):
        raise ValueError(f"Tên tệp nằm ngoài thư mục cài đặt: {member_name}")
    return destination


def download_model(progress: ProgressCallback | None = None) -> Path:
    destination = model_directory()
    if is_model_installed(destination):
        return destination
    if destination.exists():
        raise FileExistsError(
            f"Thư mục mô hình đã tồn tại nhưng không hợp lệ: {destination}"
        )

    models_root = destination.parent
    models_root.mkdir(parents=True, exist_ok=True)
    archive_path = models_root / f"{MODEL_NAME}.zip.part"

    try:
        request = urllib.request.Request(
            MODEL_URL,
            headers={"User-Agent": "VoiceType/0.1"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            total_header = response.headers.get("Content-Length")
            total = int(total_header) if total_header else None
            downloaded = 0
            with archive_path.open("wb") as archive:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    archive.write(chunk)
                    downloaded += len(chunk)
                    if progress:
                        progress(downloaded, total)

        with tempfile.TemporaryDirectory(
            dir=models_root,
            prefix="voice-type-model-",
        ) as temporary_directory:
            extraction_root = Path(temporary_directory)
            with zipfile.ZipFile(archive_path) as archive:
                for info in archive.infolist():
                    target = _safe_destination(extraction_root, info.filename)
                    file_type = (info.external_attr >> 16) & 0o170000
                    if file_type == stat.S_IFLNK:
                        raise ValueError("Gói mô hình chứa symbolic link không được hỗ trợ.")
                    if info.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(info) as source, target.open("wb") as output:
                        shutil.copyfileobj(source, output)

            staged_model = extraction_root / MODEL_NAME
            if not is_model_installed(staged_model):
                raise ValueError("Gói tải về không chứa mô hình Vosk tiếng Việt hợp lệ.")
            staged_model.replace(destination)

        return destination
    finally:
        archive_path.unlink(missing_ok=True)


def download_faster_whisper_model(
    progress: ProgressCallback | None = None,
    engine: str = "faster-whisper",
) -> Path:
    spec = WHISPER_MODELS[engine]
    destination = faster_whisper_model_directory(engine)
    if is_faster_whisper_installed(destination):
        return destination

    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        from huggingface_hub import snapshot_download

        if progress:
            progress(0, None)
        snapshot_download(
            repo_id=spec.repo_id,
            revision=spec.revision,
            local_dir=str(destination),
            allow_patterns=["model.bin", "*.json", "*.txt"],
        )
    except ImportError as error:
        raise RuntimeError(
            f"Thiếu thư viện huggingface_hub để tải {spec.label}."
        ) from error

    if not is_faster_whisper_installed(destination):
        raise ValueError(f"Gói tải về không chứa {spec.label} hợp lệ.")
    if progress:
        progress(1, 1)
    return destination


def move_models(source: Path, target: Path) -> list[str]:
    """Move the installed models from ``source`` into ``target``.

    A model whose subfolder already exists in ``target`` is left where it is.
    Returns the subfolder names that were moved.
    """
    source = source.resolve()
    target = target.resolve()
    if source == target:
        return []
    if target.is_relative_to(source):
        raise ValueError("Thư mục mới không được nằm bên trong thư mục cũ.")
    target.mkdir(parents=True, exist_ok=True)
    moved = []
    for name in model_subfolders():
        current = source / name
        if current.is_dir() and not (target / name).exists():
            # Across drives this copies, then deletes the original.
            shutil.move(str(current), str(target / name))
            moved.append(name)
    return moved
