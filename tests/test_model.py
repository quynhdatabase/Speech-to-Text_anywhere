from pathlib import Path

import pytest

from voice_type.model import _safe_destination, is_model_installed


def test_model_archive_rejects_parent_directory_entries(tmp_path: Path):
    with pytest.raises(ValueError, match="không an toàn"):
        _safe_destination(tmp_path, "../outside.txt")


def test_model_is_installed_only_when_required_files_exist(tmp_path: Path):
    assert not is_model_installed(tmp_path)

    for relative_path in (
        "am/final.mdl",
        "conf/model.conf",
        "graph/HCLG.fst",
    ):
        model_file = tmp_path / relative_path
        model_file.parent.mkdir(parents=True, exist_ok=True)
        model_file.touch()

    assert is_model_installed(tmp_path)


def test_model_accepts_split_graph_format(tmp_path: Path):
    for relative_path in (
        "am/final.mdl",
        "conf/model.conf",
        "graph/HCLr.fst",
        "graph/Gr.fst",
    ):
        model_file = tmp_path / relative_path
        model_file.parent.mkdir(parents=True, exist_ok=True)
        model_file.touch()

    assert is_model_installed(tmp_path)


def test_model_rejects_incomplete_split_graph_format(tmp_path: Path):
    for relative_path in (
        "am/final.mdl",
        "conf/model.conf",
        "graph/Gr.fst",
    ):
        model_file = tmp_path / relative_path
        model_file.parent.mkdir(parents=True, exist_ok=True)
        model_file.touch()

    assert not is_model_installed(tmp_path)


def test_faster_whisper_is_installed_only_with_required_files(tmp_path: Path):
    from voice_type.model import is_faster_whisper_installed

    assert not is_faster_whisper_installed(tmp_path)
    (tmp_path / "model.bin").touch()
    (tmp_path / "config.json").touch()
    assert not is_faster_whisper_installed(tmp_path)
    (tmp_path / "tokenizer.json").touch()
    assert is_faster_whisper_installed(tmp_path)


@pytest.mark.parametrize("engine", ["phowhisper-small", "phowhisper-medium"])
def test_phowhisper_download_uses_pinned_repository(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    engine: str,
):
    import huggingface_hub

    import voice_type.model as model_module
    from voice_type.config import WHISPER_MODELS

    calls = []

    def fake_snapshot_download(**kwargs):
        calls.append(kwargs)
        target = Path(kwargs["local_dir"])
        for name in ("model.bin", "config.json", "tokenizer.json"):
            (target / name).touch()

    monkeypatch.setattr(
        model_module,
        "faster_whisper_model_directory",
        lambda engine: tmp_path / engine,
    )
    (tmp_path / engine).mkdir()
    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_snapshot_download)

    assert model_module.download_faster_whisper_model(engine=engine) == tmp_path / engine
    spec = WHISPER_MODELS[engine]
    assert calls[0]["repo_id"] == spec.repo_id
    assert calls[0]["revision"] == spec.revision


def test_downloader_installs_official_vietnamese_archive_layout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    import io
    import zipfile

    import voice_type.model as model_module

    model_path = tmp_path / "models" / "vosk-model-vn-0.4"
    monkeypatch.setattr(model_module, "model_directory", lambda: model_path)

    archive_data = io.BytesIO()
    with zipfile.ZipFile(archive_data, "w") as archive:
        for relative_path in (
            "conf/model.conf",
            "am/final.mdl",
            "graph/HCLG.fst",
        ):
            archive.writestr(
                f"vosk-model-vn-0.4/{relative_path}",
                b"model data",
            )

    response = io.BytesIO(archive_data.getvalue())
    response.headers = {"Content-Length": str(len(archive_data.getvalue()))}
    monkeypatch.setattr(
        model_module.urllib.request,
        "urlopen",
        lambda request, timeout: response,
    )

    assert model_module.download_model() == model_path
    assert is_model_installed(model_path)


def test_move_models_moves_installed_models_only(tmp_path: Path):
    from voice_type.model import move_models

    old = tmp_path / "old"
    new = tmp_path / "new"
    (old / "vosk-model-vn-0.4" / "am").mkdir(parents=True)
    (old / "vosk-model-vn-0.4" / "am" / "final.mdl").write_text("x")
    (old / "phowhisper-small").mkdir()
    (old / "unrelated").mkdir()
    # Already in the new folder: left in the old one, not overwritten.
    (new / "phowhisper-small").mkdir(parents=True)
    (new / "phowhisper-small" / "model.bin").write_text("new")
    (old / "phowhisper-small" / "model.bin").write_text("old")

    moved = move_models(old, new)

    assert moved == ["vosk-model-vn-0.4"]
    assert (new / "vosk-model-vn-0.4" / "am" / "final.mdl").read_text() == "x"
    assert not (old / "vosk-model-vn-0.4").exists()
    assert (new / "phowhisper-small" / "model.bin").read_text() == "new"
    assert (old / "phowhisper-small" / "model.bin").read_text() == "old"
    assert (old / "unrelated").is_dir()


def test_move_models_rejects_folder_inside_old_one(tmp_path: Path):
    from voice_type.model import move_models

    with pytest.raises(ValueError):
        move_models(tmp_path, tmp_path / "inside")
    assert move_models(tmp_path, tmp_path) == []
