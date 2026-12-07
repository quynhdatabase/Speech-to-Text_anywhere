import json

from voice_type.config import AppConfig


def test_always_on_top_defaults_to_disabled(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    (tmp_path / "settings.json").write_text(
        json.dumps({"pause_seconds": 3}),
        encoding="utf-8",
    )

    assert AppConfig.load().always_on_top is False


def test_always_on_top_setting_is_saved_and_loaded(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    config = AppConfig(always_on_top=True)

    config.save()

    assert json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))[
        "always_on_top"
    ] is True
    assert AppConfig.load().always_on_top is True


def test_model_engine_setting_is_saved_and_loaded(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    config = AppConfig(model_engine="faster-whisper")

    config.save()

    assert json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))[
        "model_engine"
    ] == "faster-whisper"
    assert AppConfig.load().model_engine == "faster-whisper"


def test_unknown_model_engine_falls_back_to_vosk(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    (tmp_path / "settings.json").write_text(
        json.dumps({"model_engine": "unknown"}),
        encoding="utf-8",
    )

    assert AppConfig.load().model_engine == "vosk"


def test_phowhisper_engines_are_saved_and_loaded(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    for engine in ("phowhisper-small", "phowhisper-medium"):
        AppConfig(model_engine=engine).save()
        assert AppConfig.load().model_engine == engine


def test_each_whisper_model_has_its_own_directory():
    from voice_type.config import WHISPER_MODELS, faster_whisper_model_directory

    directories = {faster_whisper_model_directory(engine) for engine in WHISPER_MODELS}
    assert len(directories) == len(WHISPER_MODELS)
