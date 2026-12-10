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


def test_recognized_text_shows_in_tray_by_default(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    (tmp_path / "settings.json").write_text(json.dumps({}), encoding="utf-8")

    assert AppConfig.load().show_recognized_in_tray is True


def test_hiding_recognized_text_in_tray_is_saved_and_loaded(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )

    AppConfig(show_recognized_in_tray=False).save()

    assert AppConfig.load().show_recognized_in_tray is False


def test_close_to_tray_defaults_on_and_is_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    (tmp_path / "settings.json").write_text(json.dumps({}), encoding="utf-8")
    assert AppConfig.load().close_to_tray is True

    AppConfig(close_to_tray=False).save()

    assert AppConfig.load().close_to_tray is False


def test_compute_device_is_saved_and_invalid_value_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    assert AppConfig.load().compute_device == "auto"
    AppConfig(compute_device="cuda:0").save()
    assert AppConfig.load().compute_device == "cuda:0"
    (tmp_path / "settings.json").write_text('{"compute_device": "tpu"}', encoding="utf-8")
    assert AppConfig.load().compute_device == "auto"


def test_hotkey_settings_are_saved_and_bad_hotkey_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    loaded = AppConfig.load()
    assert (loaded.hotkey_enabled, loaded.hotkey) == (True, "F8")
    AppConfig(hotkey_enabled=False, hotkey="Ctrl+Alt+Space").save()
    loaded = AppConfig.load()
    assert (loaded.hotkey_enabled, loaded.hotkey) == (False, "Ctrl+Alt+Space")
    (tmp_path / "settings.json").write_text('{"hotkey": "A"}', encoding="utf-8")
    assert AppConfig.load().hotkey == "F8"


def test_models_dir_defaults_to_user_data_and_can_be_changed(tmp_path, monkeypatch):
    from voice_type import config

    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    monkeypatch.setattr(config, "_models_root", None)
    assert AppConfig.load().models_dir == ""
    assert config.models_root() == config.default_models_root()

    custom = tmp_path / "my models"
    AppConfig(models_dir=str(custom)).save()
    loaded = AppConfig.load()
    assert loaded.models_dir == str(custom)

    config.set_models_root(loaded.models_dir)
    assert config.model_directory() == custom / config.MODEL_NAME
    assert config.faster_whisper_model_directory("phowhisper-small") == (
        custom / "phowhisper-small"
    )
    config.set_models_root("")
    assert config.models_root() == config.default_models_root()


def test_invalid_models_dir_falls_back_to_default(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "voice_type.config.user_config_path",
        lambda *args, **kwargs: tmp_path,
    )
    (tmp_path / "settings.json").write_text(
        json.dumps({"models_dir": 5}), encoding="utf-8"
    )
    assert AppConfig.load().models_dir == ""
