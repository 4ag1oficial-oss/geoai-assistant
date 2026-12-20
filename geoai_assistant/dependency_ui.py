"""Non-blocking UI helper for installing the OpenAI SDK from QGIS."""

from qgis.PyQt.QtCore import QObject, Qt, QThreadPool, pyqtSignal
from qgis.PyQt.QtWidgets import QMessageBox, QProgressDialog

from .dependency import install_openai, manual_install_command
from .worker import APIWorker


class OpenAIInstaller(QObject):
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.progress = QProgressDialog(
            "Instalando openai en el Python de QGIS…\nEsto puede tardar un momento.",
            "",
            0,
            0,
            parent,
        )
        self.progress.setWindowTitle("Instalando dependencia")
        self.progress.setCancelButton(None)
        self.progress.setWindowModality(Qt.WindowModal)
        self.progress.setMinimumDuration(0)
        self._worker = None

    def install(self):
        self.progress.show()
        worker = APIWorker(install_openai)
        worker.signals.succeeded.connect(self._success)
        worker.signals.failed.connect(self._failure)
        self._worker = worker
        QThreadPool.globalInstance().start(worker)

    def _success(self, message):
        self.progress.close()
        self.succeeded.emit(message)

    def _failure(self, message):
        self.progress.close()
        self.failed.emit(message + "\n\nComando manual:\n" + manual_install_command())


def install_dependency(parent, finished=None):
    """Start installation and keep the installer alive through its parent."""
    installer = OpenAIInstaller(parent)
    if finished is not None:
        installer.succeeded.connect(lambda message: finished(True, message))
        installer.failed.connect(lambda message: finished(False, message))
    setattr(parent, "_geoai_installer", installer)
    installer.install()
    return installer


def show_install_result(parent, success, message):
    box = QMessageBox(parent)
    box.setWindowTitle("Dependencia openai")
    box.setIcon(QMessageBox.Information if success else QMessageBox.Warning)
    box.setText(message)
    if not success:
        box.setInformativeText(
            "Puedes copiar el comando manual en Complementos → Consola de Python. "
            "No uses sys.executable: en QGIS puede abrir otra ventana."
        )
    box.exec_()
