"""Centralized, non-secret defaults for plugin settings."""

from qgis.PyQt.QtCore import QSettings

ORGANIZATION = "AXOLOTE"
APPLICATION = "GeoAIAssistant"

DEFAULTS = {
    "api/endpoint": "https://integrate.api.nvidia.com/v1",
    "api/model": "nvidia/nemotron-3.5-lightning-30b-a3b",
    "api/ollama_endpoint": "http://localhost:11434/v1",
    "api/ollama_model": "llama3.1",
    "axo/icons_path": "~/.geoai/axo/",
    "axo/enabled": True,
    "ui/theme": "axo",
    "ui/language": "es",
    "ui/icons": True,
    "ui/welcome_enabled": True,
    "ui/hacker_crt_effect": False,
    "personality/active": "mexican",
}
DEPRECATED_MODELS = {
    "nvidia/llama-3.1-nemotron-70b-instruct",
    "meta/llama-3.1-70b-instruct",
    "nvidia/llama-3.1-nemotron-51b-instruct",
}


def get_settings():
    return QSettings(ORGANIZATION, APPLICATION)


def setting(key, default=None):
    if default is None:
        default = DEFAULTS.get(key)
    return get_settings().value(key, default)


def bool_setting(key, default=False):
    value = get_settings().value(key, DEFAULTS.get(key, default))
    if value is None:
        return default
    if isinstance(value, str):
        return value.lower() in {"1", "true", "yes", "on"}
    return bool(value)


def migrate_settings():
    """Replace retired model IDs and adopt the new AXO theme once."""
    settings = get_settings()
    if settings.value("api/model", "") in DEPRECATED_MODELS:
        settings.setValue("api/model", DEFAULTS["api/model"])
        settings.sync()
    if not bool_setting("ui/theme_migrated_axo", False):
        if str(settings.value("ui/theme", "")) in ("", "hacker"):
            settings.setValue("ui/theme", "axo")
        settings.setValue("ui/theme_migrated_axo", True)
        settings.sync()
