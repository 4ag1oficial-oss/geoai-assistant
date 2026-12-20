from geoai_assistant.settings import DEFAULTS, bool_setting, migrate_settings


def test_bool_setting_accepts_explicit_default(fake_settings):
    assert bool_setting("legal/accepted", False) is False
    assert bool_setting("axo/enabled") is True
    fake_settings["legal/accepted"] = "true"
    assert bool_setting("legal/accepted", False) is True


def test_default_language_is_spanish():
    assert DEFAULTS["ui/language"] == "es"


def test_retired_nvidia_model_is_migrated(fake_settings):
    fake_settings["api/model"] = "nvidia/llama-3.1-nemotron-70b-instruct"
    migrate_settings()
    assert fake_settings["api/model"] == DEFAULTS["api/model"]
    assert "nemotron-3.5" in DEFAULTS["api/model"]


def test_hacker_theme_migrates_to_axo_once(fake_settings):
    fake_settings["ui/theme"] = "hacker"
    migrate_settings()
    assert fake_settings["ui/theme"] == "axo"
    assert fake_settings["ui/theme_migrated_axo"] is True
    fake_settings["ui/theme"] = "hacker"
    migrate_settings()
    assert fake_settings["ui/theme"] == "hacker"  # user choice is respected afterwards


def test_custom_theme_is_not_overwritten(fake_settings):
    fake_settings["ui/theme"] = "light"
    migrate_settings()
    assert fake_settings["ui/theme"] == "light"
    assert fake_settings["ui/theme_migrated_axo"] is True
