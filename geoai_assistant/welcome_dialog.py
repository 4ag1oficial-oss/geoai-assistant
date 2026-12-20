"""Once-per-QGIS-session welcome with personality-specific copy."""

from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtWidgets import QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .axo_pet import AxoPet
from .i18n import current_language, tr
from .personality import get_profile
from .prompts import get_presets
from .settings import bool_setting, get_settings, setting
from .theme import apply_theme


class WelcomeDialog(QDialog):
    presetChosen = pyqtSignal(str)
    settingsRequested = pyqtSignal()

    def __init__(self, personality=None, parent=None, language=None):
        super().__init__(parent)
        self.language = language or current_language()
        self.setWindowTitle(tr("welcome.title", self.language))
        profile = get_profile(personality, self.language)
        root = QHBoxLayout(self)
        self.axo = AxoPet(parent=self)
        self.axo.set_state("welcome", animate=False)
        self.axo.set_personality(profile)
        root.addWidget(self.axo)
        column = QVBoxLayout()
        root.addLayout(column)
        text = QLabel(profile["greeting_welcome"])
        text.setWordWrap(True)
        column.addWidget(text)
        column.addWidget(QLabel(tr("welcome.question", self.language)))
        self.presets = QComboBox()
        self.presets.addItems(get_presets(self.language).keys())
        column.addWidget(self.presets)
        go = QPushButton(tr("welcome.go", self.language))
        go.clicked.connect(self._choose)
        settings = QPushButton(tr("welcome.settings", self.language))
        settings.clicked.connect(self.settingsRequested.emit)
        no = QPushButton(tr("welcome.no", self.language))
        no.clicked.connect(self.reject)
        column.addWidget(go)
        column.addWidget(settings)
        column.addWidget(no)
        self.never = QCheckBox(tr("welcome.never", self.language))
        self.never.setChecked(not bool_setting("ui/welcome_enabled"))
        self.never.toggled.connect(self._persist)
        column.addWidget(self.never)
        apply_theme(self, str(setting("ui/theme")))

    def _persist(self, checked):
        get_settings().setValue("ui/welcome_enabled", not checked)

    def _choose(self):
        self.presetChosen.emit(self.presets.currentText())
        self.accept()
