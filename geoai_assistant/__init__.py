"""AXOLOTE_GeoAI Assistant plugin for QGIS."""


def classFactory(iface):
    """Load the QGIS plugin."""
    from .plugin import GeoAIAssistantPlugin

    return GeoAIAssistantPlugin(iface)
