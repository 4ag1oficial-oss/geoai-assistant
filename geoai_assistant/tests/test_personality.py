import pytest

from geoai_assistant.personality import (
    PROFILES,
    PROFILES_EN,
    REQUIRED_FIELDS,
    Personality,
    PersonalityManager,
    get_profile,
)
from geoai_assistant.prompts import BASE_SYSTEM_PROMPT, build_system_prompt, validate_generated_code


def test_profiles_are_complete():
    for personality in Personality:
        assert REQUIRED_FIELDS <= PROFILES[personality].keys()
        assert REQUIRED_FIELDS <= PROFILES_EN[personality].keys()
        assert len(PROFILES[personality]["thinking_messages"]) >= 5
        assert len(PROFILES_EN[personality]["thinking_messages"]) >= 5


def test_prompt_contains_suffix_and_invariant():
    prompt = build_system_prompt("capas=1", Personality.PIRATE, "es")
    assert PROFILES[Personality.PIRATE]["code_system_suffix"] in prompt
    assert BASE_SYSTEM_PROMPT in prompt
    assert "jamás al código" in prompt
    assert "únicamente en español" in prompt
    assert "native:buffer" in prompt
    assert "nunca uses el prefijo `qgs:`" in prompt


def test_english_prompt_requests_english_explanation():
    prompt = build_system_prompt("layers=1", Personality.PIRATE, "en")
    assert PROFILES_EN[Personality.PIRATE]["code_system_suffix"] in prompt
    assert "ONLY in English" in prompt
    assert "never to the code" in prompt


def test_get_profile_is_language_aware():
    assert get_profile(Personality.TECHNICAL, "es")["label"] == "Técnico 🤖"
    assert get_profile(Personality.TECHNICAL, "en")["label"] == "Technical 🤖"


def test_empty_custom_profile_uses_safe_defaults(fake_settings):
    profile = get_profile(Personality.CUSTOM, "es")
    assert profile["success_messages"]
    assert profile["code_system_suffix"] == PROFILES[Personality.CUSTOM]["code_system_suffix"]


def test_personality_change_emits_signal(monkeypatch, qtbot):
    stored = {}
    monkeypatch.setattr(
        "geoai_assistant.personality.get_settings",
        lambda: type("Settings", (), {"setValue": lambda self, key, value: stored.update({key: value})})(),
    )
    manager = PersonalityManager()
    with qtbot.waitSignal(manager.personalityChanged) as blocker:
        manager.set_personality(Personality.KAWAII)
    assert blocker.args == [Personality.KAWAII]
    assert get_profile(manager.active, "es")["label"] == "Kawaii 🌸"


def test_personality_does_not_inject_humor_into_code():
    code = "layer = QgsProject.instance().activeLayer()\nprint(layer.name())"
    validate_generated_code(code)
    for bad_code in ("layer = 1  # ya quedó, güey 😎", "mi_compita = 1", "x = 1  # Arr marinero"):
        with pytest.raises(ValueError, match="personalidad"):
            validate_generated_code(bad_code)
    for personality in Personality:
        prompt = build_system_prompt(personality=personality, language="es")
        assert "NO añadas comentarios" in prompt
