"""QGIS plugin entry point."""

from pathlib import Path

from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMessageBox

from .dependency import manual_install_command, openai_available
from .dependency_ui import install_dependency, show_install_result
from .dock_widget import GeoAIDockWidget
from .i18n import tr
from .settings import bool_setting, get_settings, migrate_settings


class GeoAIAssistantPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.dock = None
        self.action = None
        self.welcome_shown_this_session = False
        self._dependency_checked = False

    def initGui(self):
        self.welcome_shown_this_session = False
        self._dependency_checked = False
        migrate_settings()
        icon_path = Path(__file__).parent / "resources" / "icon.svg"
        self.action = QAction(QIcon(str(icon_path)), "AXOLOTE_GeoAI Assistant", self.iface.mainWindow())
        self.action.setCheckable(True)
        self.action.triggered.connect(self.toggle_dock)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu("&AXOLOTE GeoAI", self.action)
        QTimer.singleShot(800, self.ensure_openai_dependency)

    def ensure_openai_dependency(self):
        """Offer a first-run install without blocking QGIS."""
        if self._dependency_checked:
            return
        self._dependency_checked = True
        if openai_available():
            return
        box = QMessageBox(self.iface.mainWindow())
        box.setWindowTitle(tr("plugin.dependency.title"))
        box.setIcon(QMessageBox.Question)
        box.setText(tr("plugin.dependency.text"))
        box.setInformativeText(tr("plugin.dependency.info"))
        box.setDetailedText(tr("plugin.dependency.detail") + "\n" + manual_install_command())
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.Yes)
        if box.exec_() != QMessageBox.Yes:
            return
        install_dependency(self.iface.mainWindow(), self._dependency_finished)

    def _dependency_finished(self, success, message):
        show_install_result(self.iface.mainWindow(), success, message)
        if success and self.dock is not None:
            self.dock.status.setText(tr("dock.openai_ready", self.dock._language))

    def toggle_dock(self, checked):
        if self.dock is not None:
            try:
                from qgis.PyQt import sip

                deleted = sip.isdeleted(self.dock)
            except Exception:
                deleted = False
            if deleted:
                self.dock = None
        if self.dock is None:
            self.dock = GeoAIDockWidget(self.iface, self.iface.mainWindow())
            self.iface.addDockWidget(2, self.dock)
        self.dock.setVisible(checked)
        if checked:
            if not bool_setting("legal/accepted", False):
                accepted = QMessageBox.warning(
                    self.iface.mainWindow(),
                    tr("plugin.legal.title"),
                    tr("plugin.legal.text"),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if accepted != QMessageBox.Yes:
                    self.action.setChecked(False)
                    self.dock.hide()
                    return
                get_settings().setValue("legal/accepted", True)
            if not self.welcome_shown_this_session and bool_setting("ui/welcome_enabled"):
                self.welcome_shown_this_session = True
                self.dock.show_welcome()

    def unload(self):
        if self.action is not None:
            self.iface.removePluginMenu("&AXOLOTE GeoAI", self.action)
            self.iface.removeToolBarIcon(self.action)
        if self.dock is not None:
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None
