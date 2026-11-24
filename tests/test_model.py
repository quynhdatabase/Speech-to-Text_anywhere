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
    assert is_faster_whisper_installed(tmp_path)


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
