"""Settings for API, appearance, language and personality (compact tabs)."""

import json

from qgis.PyQt.QtCore import QThreadPool, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .dependency import openai_available
from .dependency_ui import install_dependency, show_install_result
from .i18n import LANGUAGES, current_language, tr
from .llm_client import LLMClient, normalize_endpoint
from .personality import Personality, get_profile
from .settings import get_settings, migrate_settings, setting
from .theme import apply_theme
from .worker import APIWorker


class SettingsDialog(QDialog):
    themeChanged = pyqtSignal(str)
    personalityChanged = pyqtSignal(object)
    languageChanged = pyqtSignal(str)
    iconsChanged = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.resize(560, 430)
        self.language = current_language()
        migrate_settings()
        self.settings = get_settings()
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        # ------------------------------------------------------ API tab
        self.api_page = QWidget()
        api_page_layout = QVBoxLayout(self.api_page)
        api_page_layout.setContentsMargins(8, 8, 8, 8)
        self.api_group = QGroupBox()
        self.api_form = QFormLayout(self.api_group)
        self.api_key = QLineEdit(str(setting("api/key", "") or ""))
        self.api_key.setObjectName("settingsApiKey")
        self.api_key.setEchoMode(QLineEdit.Password)
        self.endpoint = QLineEdit(str(setting("api/endpoint")))
        self.endpoint.setObjectName("settingsEndpoint")
        self.model = QLineEdit(str(setting("api/model")))
        self.model.setObjectName("settingsModel")
        self.api_form.addRow("API Key", self.api_key)
        self.api_form.addRow("Endpoint", self.endpoint)
        self.api_form.addRow(tr("settings.api.model", self.language), self.model)
        self.detect_button = QPushButton()
        self.detect_button.clicked.connect(self.detect_models)
        self.api_form.addRow(self.detect_button)
        self.test_button = QPushButton()
        self.test_button.clicked.connect(self.test_connection)
        self.api_form.addRow(self.test_button)
        self.dependency_status = QLabel()
        self.dependency_status.setWordWrap(True)
        self.install_button = QPushButton()
        self.install_button.clicked.connect(self.install_openai_dependency)
        self.api_form.addRow(self.dependency_status)
        self.api_form.addRow(self.install_button)
        api_page_layout.addWidget(self.api_group)
        api_page_layout.addStretch(1)
        self.tabs.addTab(self.api_page, "")

        # ----------------------------------------------- Appearance tab
        self.appearance_page = QWidget()
        appearance_layout = QVBoxLayout(self.appearance_page)
        appearance_layout.setContentsMargins(8, 8, 8, 8)
        self.appearance_group = QGroupBox()
        self.appearance_form = QFormLayout(self.appearance_group)
        self.theme = QComboBox()
        self.theme.addItems(["axo", "hacker", "dark", "light"])
        self.theme.setCurrentText(str(setting("ui/theme")))
        self.language_combo = QComboBox()
        for code, name in LANGUAGES.items():
            self.language_combo.addItem(name, code)
        index = self.language_combo.findData(self.language)
        self.language_combo.setCurrentIndex(max(0, index))
        self.language_combo.currentIndexChanged.connect(self._language_changed)
        self.personality = QComboBox()
        self._reload_personalities()
        self.personality.currentIndexChanged.connect(self._toggle_custom)
        self.icons_check = QCheckBox()
        self.icons_check.setChecked(bool(setting("ui/icons", True)))
        self.appearance_form.addRow(tr("settings.appearance.theme", self.language), self.theme)
        self.appearance_form.addRow(tr("settings.appearance.language", self.language), self.language_combo)
        self.appearance_form.addRow(tr("settings.appearance.personality", self.language), self.personality)
        self.appearance_form.addRow(tr("settings.appearance.icons", self.language), self.icons_check)
        appearance_layout.addWidget(self.appearance_group)
        self.custom_group = QGroupBox()
        self.custom_form = QFormLayout(self.custom_group)
        self.custom_suffix = QPlainTextEdit()
        self.custom_suffix.setFixedHeight(56)
        self.custom_success = QPlainTextEdit()
        self.custom_success.setFixedHeight(64)
        self.custom_error = QPlainTextEdit()
        self.custom_error.setFixedHeight(64)
        self.custom_form.addRow(tr("settings.custom.suffix", self.language), self.custom_suffix)
        self.custom_form.addRow(tr("settings.custom.success", self.language), self.custom_success)
        self.custom_form.addRow(tr("settings.custom.error", self.language), self.custom_error)
        appearance_layout.addWidget(self.custom_group)
        appearance_layout.addStretch(1)
        self.tabs.addTab(self.appearance_page, "")
        self._load_custom()

        # ------------------------------------------------------- buttons
        buttons = QHBoxLayout()
        self.save_button = QPushButton()
        self.save_button.clicked.connect(self.save)
        self.cancel_button = QPushButton()
        self.cancel_button.clicked.connect(self.reject)
        buttons.addStretch()
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.save_button)
        layout.addLayout(buttons)

        self._retranslate()
        self._toggle_custom()
        self._refresh_dependency_status()
        apply_theme(self, self.theme.currentText())

    # ------------------------------------------------------------ language
    def _language_changed(self, index):
        code = self.language_combo.itemData(index)
        if not code or code == self.language:
            return
        self.language = code
        self.settings.setValue("ui/language", code)
        self.settings.sync()
        self._reload_personalities()
        self._retranslate()
        self.languageChanged.emit(code)

    def _reload_personalities(self):
        current = self.personality.currentData() or str(setting("personality/active"))
        self.personality.blockSignals(True)
        self.personality.clear()
        for item in Personality:
            self.personality.addItem(get_profile(item, self.language)["label"], item.value)
        index = self.personality.findData(current)
        self.personality.setCurrentIndex(max(0, index))
        self.personality.blockSignals(False)

    def _retranslate(self):
        language = self.language
        self.setWindowTitle(tr("settings.title", language))
        self.tabs.setTabText(0, tr("settings.tab.connection", language))
        self.tabs.setTabText(1, tr("settings.tab.appearance", language))
        self.api_group.setTitle(tr("settings.group.api", language))
        self.detect_button.setText(tr("settings.api.detect", language))
        self.test_button.setText(tr("settings.api.test", language))
        self.install_button.setText(tr("settings.api.install", language))
        self.appearance_group.setTitle(tr("settings.appearance.group", language))
        self.custom_group.setTitle(tr("settings.custom.group", language))
        self.custom_suffix.setPlaceholderText(tr("settings.custom.suffix_placeholder", language))
        self.custom_success.setPlaceholderText(tr("settings.custom.success_placeholder", language))
        self.custom_error.setPlaceholderText(tr("settings.custom.error_placeholder", language))
        self.save_button.setText(tr("settings.save", language))
        self.cancel_button.setText(tr("settings.cancel", language))
        self._set_form_labels(
            self.api_form,
            {
                self.api_key: "settings.api.key",
                self.endpoint: "settings.api.endpoint",
                self.model: "settings.api.model",
            },
        )
        self._set_form_labels(
            self.appearance_form,
            {
                self.theme: "settings.appearance.theme",
                self.language_combo: "settings.appearance.language",
                self.personality: "settings.appearance.personality",
            },
        )
        self.icons_check.setText(tr("settings.appearance.icons", language))
        self._set_form_labels(
            self.custom_form,
            {
                self.custom_suffix: "settings.custom.suffix",
                self.custom_success: "settings.custom.success",
                self.custom_error: "settings.custom.error",
            },
        )
        self._refresh_dependency_status()

    def _set_form_labels(self, form, mapping):
        for widget, key in mapping.items():
            label = form.labelForField(widget)
            if label is not None:
                label.setText(tr(key, self.language))

    def _load_custom(self):
        try:
            profile = json.loads(str(setting("personality/custom_profile", "{}") or "{}"))
        except json.JSONDecodeError:
            profile = {}
        self.custom_suffix.setPlainText(profile.get("code_system_suffix", ""))
        self.custom_success.setPlainText("\n".join(profile.get("success_messages", [])))
        self.custom_error.setPlainText("\n".join(profile.get("error_messages", [])))

    def _toggle_custom(self):
        self.custom_group.setVisible(self.personality.currentData() == Personality.CUSTOM.value)

    def _refresh_dependency_status(self):
        if openai_available():
            self.dependency_status.setText(tr("settings.dep.installed", self.language))
        else:
            self.dependency_status.setText(tr("settings.dep.missing", self.language))

    def install_openai_dependency(self):
        self.install_button.setEnabled(False)
        install_dependency(self, self._dependency_finished)

    def _dependency_finished(self, success, message):
        self.install_button.setEnabled(True)
        self._refresh_dependency_status()
        show_install_result(self, success, message)

    def _ensure_openai(self):
        if openai_available():
            return True
        answer = QMessageBox.question(
            self,
            tr("settings.missing_openai.title", self.language),
            tr("settings.missing_openai.text", self.language),
        )
        if answer == QMessageBox.Yes:
            self.install_openai_dependency()
        return False

    def _normalized_endpoint(self):
        """Clean the endpoint field in place and return the current value."""
        try:
            normalized = normalize_endpoint(self.endpoint.text())
        except ValueError:
            return self.endpoint.text().strip()
        if normalized != self.endpoint.text().strip():
            self.endpoint.setText(normalized)
        return normalized

    def detect_models(self):
        if not self._ensure_openai():
            return
        self.detect_button.setEnabled(False)
        self.detect_button.setText(tr("settings.api.querying", self.language))
        client = LLMClient(
            self.api_key.text(),
            self._normalized_endpoint(),
            self.model.text(),
            language=self.language,
        )
        worker = APIWorker(client.list_models)
        worker.signals.succeeded.connect(self._models_found)
        worker.signals.failed.connect(self._models_failed)
        self._models_worker = worker
        QThreadPool.globalInstance().start(worker)

    def _models_found(self, models):
        self.detect_button.setEnabled(True)
        self.detect_button.setText(tr("settings.api.detect", self.language))
        if not models:
            QMessageBox.information(
                self,
                tr("settings.models.empty.title", self.language),
                tr("settings.models.empty.text", self.language),
            )
            return
        excluded = (
            "embed",
            "clip",
            "detector",
            "safety",
            "guard",
            "pii",
            "rerank",
            "riva",
            "decision",
            "cosmos",
            "calibration",
        )
        chat_models = [model for model in models if not any(token in model.lower() for token in excluded)]
        if chat_models:
            models = chat_models
        current = self.model.text().strip()
        index = models.index(current) if current in models else 0
        selected, accepted = QInputDialog.getItem(
            self,
            tr("settings.models.choose.title", self.language),
            tr("settings.models.choose.label", self.language),
            models,
            index,
            False,
        )
        if accepted and selected:
            self.model.setText(selected)

    def _models_failed(self, message):
        self.detect_button.setEnabled(True)
        self.detect_button.setText(tr("settings.api.detect", self.language))
        QMessageBox.warning(self, tr("settings.models.failed.title", self.language), message)

    def test_connection(self):
        if not self._ensure_openai():
            return
        self.test_button.setEnabled(False)
        self.test_button.setText(tr("settings.api.testing", self.language))
        client = LLMClient(
            self.api_key.text(),
            self._normalized_endpoint(),
            self.model.text(),
            language=self.language,
        )
        worker = APIWorker(client.test_connection)
        worker.signals.succeeded.connect(lambda _: self._test_finished(tr("settings.test.ok", self.language)))
        worker.signals.failed.connect(self._test_finished)
        self._test_worker = worker
        QThreadPool.globalInstance().start(worker)

    def _test_finished(self, message):
        self.test_button.setEnabled(True)
        self.test_button.setText(tr("settings.api.test", self.language))
        if "HTTP 410" in message or "HTTP 404" in message:
            answer = QMessageBox.question(
                self,
                tr("settings.retired.title", self.language),
                message + "\n\n" + tr("settings.retired.question", self.language),
            )
            if answer == QMessageBox.Yes:
                self.detect_models()
                return
        QMessageBox.information(self, tr("settings.test.title", self.language), message)

    def save(self):
        values = {
            "api/key": self.api_key.text(),
            "api/endpoint": self._normalized_endpoint(),
            "api/model": self.model.text().strip(),
            "ui/theme": self.theme.currentText(),
            "ui/language": self.language,
            "ui/icons": bool(self.icons_check.isChecked()),
            "personality/active": self.personality.currentData(),
        }
        for key, value in values.items():
            self.settings.setValue(key, value)
        custom = {
            "code_system_suffix": self.custom_suffix.toPlainText(),
            "success_messages": self.custom_success.toPlainText().splitlines(),
            "error_messages": self.custom_error.toPlainText().splitlines(),
        }
        self.settings.setValue("personality/custom_profile", json.dumps(custom, ensure_ascii=False))
        self.settings.sync()
        self.themeChanged.emit(self.theme.currentText())
        self.personalityChanged.emit(Personality(self.personality.currentData()))
        self.languageChanged.emit(self.language)
        self.iconsChanged.emit(bool(self.icons_check.isChecked()))
        self.accept()
