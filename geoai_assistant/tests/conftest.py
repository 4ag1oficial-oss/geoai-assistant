"""Lightweight QGIS stubs so unit tests run without a QGIS installation."""

import sys
import types

import pytest
from PyQt5 import QtCore, QtGui, QtWidgets

qgis = types.ModuleType("qgis")
qgis.__path__ = []
qgis_pyqt = types.ModuleType("qgis.PyQt")
qgis_pyqt.__path__ = []
for name, module in (("QtCore", QtCore), ("QtGui", QtGui), ("QtWidgets", QtWidgets)):
    setattr(qgis_pyqt, name, module)
    sys.modules["qgis.PyQt." + name] = module
qgis.PyQt = qgis_pyqt
sys.modules["qgis"] = qgis
sys.modules["qgis.PyQt"] = qgis_pyqt
qgis_core = types.ModuleType("qgis.core")
qgis_core.QgsProject = type("QgsProject", (), {})
qgis_core.QgsProcessingParameterDefinition = type("QgsProcessingParameterDefinition", (), {"FlagRequired": 1})
qgis.core = qgis_core
sys.modules["qgis.core"] = qgis_core
processing = types.ModuleType("processing")
processing.run = lambda *args, **kwargs: None
sys.modules["processing"] = processing


@pytest.fixture
def fake_settings(monkeypatch):
    values = {}

    class Settings:
        def value(self, key, default=None):
            return values.get(key, default)

        def setValue(self, key, value):
            values[key] = value

        def sync(self):
            pass

    monkeypatch.setattr("geoai_assistant.settings.get_settings", lambda: Settings())
    return values
