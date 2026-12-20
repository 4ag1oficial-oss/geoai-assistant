from geoai_assistant.i18n import DEFAULT_LANGUAGE, LANGUAGES, STRINGS, current_language, tr
from geoai_assistant.prompts import get_presets


def test_languages_include_spanish_and_english():
    assert DEFAULT_LANGUAGE == "es"
    assert {"es", "en"} <= set(LANGUAGES)
    assert set(STRINGS["es"]) == set(STRINGS["en"])


def test_translation_switches_language():
    assert tr("dock.button.generate", "es") == "Generar código"
    assert tr("dock.button.generate", "en") == "Generate code"
    assert tr("axo.state.thinking", "en") == "AXO is thinking"


def test_translation_formatting_and_fallback(fake_settings):
    fake_settings["ui/icons"] = True
    text = tr("axo.tooltip", "en", state="AXO resting")
    assert text == "🦎 AXO · AXO resting"
    assert tr("axo.tooltip", "en", state="AXO resting", icons=False) == "AXO · AXO resting"
    assert tr("missing.key", "en") == "missing.key"


def test_current_language_falls_back_to_spanish(fake_settings):
    assert current_language() == "es"
    fake_settings["ui/language"] = "en"
    assert current_language() == "en"
    fake_settings["ui/language"] = "fr"
    assert current_language() == "es"


def test_presets_are_localized():
    spanish = get_presets("es")
    english = get_presets("en")
    assert list(spanish) != list(english)
    assert all(isinstance(value, str) for value in spanish.values())
    assert english["A 500 m buffer"].startswith("Create a 500 m buffer")
    assert spanish["Un buffer de 500 m"].startswith("Crea un buffer")
