"""Chat bubbles and cards used by the GeoAI conversation dock."""

from qgis.PyQt.QtCore import QRect, QSize, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QFont, QKeySequence, QPainter
from qgis.PyQt.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QShortcut,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .syntax_highlighter import PythonHighlighter


class ChatBubble(QFrame):
    """A single chat message: full-width user bubble with theme colors, or assistant bubble with author header."""

    def __init__(self, author, text, role="assistant", parent=None):
        super().__init__(parent)
        self.role = role
        self.setObjectName("chatBubbleUser" if role == "user" else "chatBubbleAssistant")
        # User bubbles expand to the full chat width; assistant bubbles size to content
        if role == "user":
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        else:
            self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 8)
        layout.setSpacing(3)

        if role == "user":
            # Full-width user bubble with theme color, wrapped lines
            self.body = QLabel(text)
            self.body.setObjectName("chatBubbleUserBody")
            self.body.setWordWrap(True)
            self.body.setTextFormat(Qt.PlainText)
            self.body.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            self.body.setMinimumWidth(0)
            self.body.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.body.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
            layout.addWidget(self.body)
        else:
            # Assistant bubble: small author header + readable text body, wrapped lines
            self.author = QLabel(author)
            self.author.setObjectName("chatAuthor")
            layout.addWidget(self.author)
            self.body = QLabel(text)
            self.body.setObjectName("chatBody")
            self.body.setWordWrap(True)
            self.body.setTextFormat(Qt.PlainText)
            self.body.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            self.body.setMinimumWidth(0)
            self.body.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.body.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
            layout.addWidget(self.body)

    def set_text(self, text):
        self.body.setText(text)

    def set_author(self, author):
        self.author.setText(author)


class ContextCard(QFrame):
    """Collapsible card with the current QGIS context."""

    def __init__(self, title, toggle_title, text, parent=None):
        super().__init__(parent)
        self.setObjectName("chatCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 8)
        self.header = QLabel(title)
        self.header.setObjectName("chatAuthor")
        layout.addWidget(self.header)
        self.toggle = QToolButton()
        self.toggle.setText(toggle_title)
        self.toggle.setCheckable(True)
        self.toggle.setArrowType(Qt.RightArrow)
        self.toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.toggle.setObjectName("chatChip")
        layout.addWidget(self.toggle, alignment=Qt.AlignLeft)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setPlainText(text)
        self.text.setObjectName("chatContext")
        self.text.setMinimumHeight(120)
        self.text.hide()
        layout.addWidget(self.text)
        self.toggle.toggled.connect(self._toggled)

    def _toggled(self, visible):
        self.text.setVisible(visible)
        self.toggle.setArrowType(Qt.DownArrow if visible else Qt.RightArrow)


class _LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self):
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self._editor.line_number_area_paint_event(event)


class CodeEditor(QPlainTextEdit):
    """Plain text editor with a gutter that shows line numbers."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._line_number_area = _LineNumberArea(self)
        self.blockCountChanged.connect(self._update_line_number_area_width)
        self.updateRequest.connect(self._update_line_number_area)
        self._update_line_number_area_width()

    def line_number_area_width(self):
        digits = max(2, len(str(max(1, self.blockCount()))))
        return 10 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_line_number_area_width(self, *_):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_number_area(self, rect, dy):
        if dy:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(0, rect.y(), self._line_number_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_number_area_width()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        contents = self.contentsRect()
        self._line_number_area.setGeometry(
            QRect(contents.left(), contents.top(), self.line_number_area_width(), contents.height())
        )

    def line_number_area_paint_event(self, event):
        painter = QPainter(self._line_number_area)
        painter.fillRect(event.rect(), QColor("#0d0d12"))
        block = self.firstVisibleBlock()
        number = block.blockNumber()
        top = self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
        bottom = top + self.blockBoundingRect(block).height()
        font = QFont(self.font())
        font.setPointSizeF(max(7.0, self.font().pointSizeF() - 1))
        painter.setFont(font)
        painter.setPen(QColor("#7a5464"))
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.drawText(
                    0,
                    int(top),
                    self._line_number_area.width() - 6,
                    int(self.blockBoundingRect(block).height()),
                    Qt.AlignRight | Qt.AlignTop,
                    str(number + 1),
                )
            block = block.next()
            top = bottom
            bottom = top + self.blockBoundingRect(block).height()
            number += 1
        painter.end()


class CodeCard(QFrame):
    """Code panel only: title, verification badge, editable code + actions.

    Layout follows the 3-zone footer proposal:
    - header: title, compact icon toolbar (copy / edit / dry-run) and mode badge;
    - body: syntax-highlighted code editor with its own right-click edit menu;
    - footer: non-clickable state badge (left), compact secondary buttons and
      ONE contextual primary button (Run ? New query ? Retry) plus a ? menu.
    """

    executeRequested = pyqtSignal()
    retryRequested = pyqtSignal()
    newQueryRequested = pyqtSignal()
    dryRunRequested = pyqtSignal()
    dryRunSelectionRequested = pyqtSignal(str)
    undoRequested = pyqtSignal()
    consoleToggleRequested = pyqtSignal()
    historyRequested = pyqtSignal()
    exportRequested = pyqtSignal()
    editPromptRequested = pyqtSignal()
    codeChanged = pyqtSignal()
    copied = pyqtSignal()
    editToggled = pyqtSignal(bool)

    DEFAULT_TRANSLATIONS = {
        "state.generating": "⟳ Generando…",
        "state.ready": "> Código listo",
        "state.dryrun_ok": "✔ Dry-Run correcto",
        "state.dryrun_warn": "⚠ {count} aviso(s)",
        "state.executing": "▶ Ejecutando…",
        "state.executed": "✔ Ejecutado · {count} capa(s) nueva(s)",
        "state.error": "✖ Error",
        "state.undone": "↶ Deshecho",
        "button.new_query": "＋ Nueva consulta",
        "button.retry": "⟳ Reintentar con este error",
        "button.edit": "✎ Editar",
        "button.edit_prompt": "✎ Editar prompt",
        "button.copy": "⧉ Copiar",
        "button.dry_run": "✓ Dry-Run",
        "button.undo": "↶ Deshacer",
        "button.console": "Consola",
        "button.history": "⏱ Historial",
        "button.export": "💾 Exportar .py",
        "button.run": "▶ Ejecutar en QGIS",
        "badge.readonly": "Solo lectura",
        "badge.editable": "✎ Editable",
        "editor.copy": "⧉ Copiar",
        "editor.select_all": "Seleccionar todo",
        "editor.dry_run": "✓ Simular selección",
        "editor.run": "▶ Ejecutar código",
        "tooltip.more": "Más acciones: editar, copiar, simular, ejecutar, deshacer, consola e historial",
        "tooltip.undo": "Deshacer (elimina {count} capa(s) creada(s))",
        "tooltip.console": "Mostrar u ocultar la consola de resultados",
    }

    def __init__(self, title, code, edit_label, run_label, theme, parent=None):
        super().__init__(parent)
        self.setObjectName("chatCard")
        self._translations = dict(self.DEFAULT_TRANSLATIONS)
        self._run_label = run_label or self._translations["button.run"]
        self._translations["button.run"] = self._run_label
        self._edit_label = edit_label or self._translations["button.edit"]
        self._state = "ready"
        self._state_count = 0
        self._state_badge_override = None
        self._state_before_run = "ready"
        self._undo_count = 0
        self._executed = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 8)
        layout.setSpacing(6)

        # ------------------------------------------------------------ header
        header_row = QHBoxLayout()
        header_row.setSpacing(4)
        self.header = QLabel(title)
        self.header.setObjectName("chatAuthor")
        self.header.setWordWrap(True)
        header_row.addWidget(self.header, 1)
        self.mode_badge = QLabel()
        self.mode_badge.setObjectName("chatCodeBadge")
        self.mode_badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        header_row.addWidget(self.mode_badge, 0, Qt.AlignVCenter)

        self.copy_compact = QToolButton()
        self.copy_compact.setObjectName("chatIconButton")
        self.copy_compact.setCursor(Qt.PointingHandCursor)
        header_row.addWidget(self.copy_compact, 0)
        self.edit_compact = QToolButton()
        self.edit_compact.setObjectName("chatIconButton")
        self.edit_compact.setCheckable(True)
        self.edit_compact.setChecked(True)
        self.edit_compact.setCursor(Qt.PointingHandCursor)
        header_row.addWidget(self.edit_compact, 0)
        self.dry_run_compact = QToolButton()
        self.dry_run_compact.setObjectName("chatIconButton")
        self.dry_run_compact.setCursor(Qt.PointingHandCursor)
        header_row.addWidget(self.dry_run_compact, 0)
        layout.addLayout(header_row)

        self.badge = QLabel("")
        self.badge.setObjectName("chatCodeBadge")
        self.badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        layout.addWidget(self.badge, 0, Qt.AlignLeft)

        # -------------------------------------------------------------- body
        self.code_edit = CodeEditor()
        self.code_edit.setObjectName("chatCode")
        self.code_edit.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.code_edit.setPlainText(code)
        self.code_edit.setMinimumHeight(200)
        self.code_edit.setContextMenuPolicy(Qt.CustomContextMenu)
        self.code_edit.customContextMenuRequested.connect(self._show_editor_menu)
        self.highlighter = PythonHighlighter(self.code_edit.document(), theme)
        layout.addWidget(self.code_edit)

        # ------------------------------------------- legacy hidden buttons
        # Kept alive for signals/back-compat; only the new controls are shown.
        self.edit_button = QPushButton(self._edit_label)
        self.edit_button.setObjectName("chatChip")
        self.edit_button.setCheckable(True)
        self.edit_button.setChecked(True)
        self.copy_button = QPushButton()
        self.copy_button.setObjectName("chatChip")
        self.dry_run_button = QPushButton()
        self.dry_run_button.setObjectName("chatChip")
        self.undo_button = QPushButton()
        self.undo_button.setObjectName("chatChip")
        for button in (self.edit_button, self.copy_button, self.dry_run_button, self.undo_button):
            button.hide()

        # ------------------------------------------------------------ footer
        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.state_badge = QLabel("")
        self.state_badge.setObjectName("stateBadge")
        self.state_badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        footer.addWidget(self.state_badge, 0)

        self.footer_console_button = QPushButton()
        self.footer_console_button.setObjectName("chatChip")
        self.footer_console_button.clicked.connect(self.consoleToggleRequested.emit)
        self.footer_console_button.hide()
        footer.addWidget(self.footer_console_button, 0)

        self.footer_undo_button = QPushButton()
        self.footer_undo_button.setObjectName("chatChip")
        self.footer_undo_button.clicked.connect(self.undo_button.click)
        self.footer_undo_button.hide()
        footer.addWidget(self.footer_undo_button, 0)
        footer.addStretch(1)

        self.run_button = QPushButton(self._run_label)
        self.run_button.setObjectName("chatRunButton")
        footer.addWidget(self.run_button, 0)

        self.actions_button = QToolButton()
        self.actions_button.setObjectName("moreButton")
        self.actions_button.setText("⋯")
        self.actions_button.setPopupMode(QToolButton.InstantPopup)
        self.actions_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.actions_button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        footer.addWidget(self.actions_button, 0)
        layout.addLayout(footer)

        # --------------------------------------------------------- ? menu
        self.actions_menu = QMenu(self.actions_button)
        self.actions_menu.setMinimumWidth(240)
        self.edit_action = self.actions_menu.addAction("")
        self.edit_action.setCheckable(True)
        self.edit_action.setChecked(True)
        self.prompt_action = self.actions_menu.addAction("")
        self.copy_action = self.actions_menu.addAction("")
        self.actions_menu.addSeparator()
        self.dry_run_action = self.actions_menu.addAction("")
        self.execute_action = self.actions_menu.addAction("")
        self.actions_menu.addSeparator()
        self.undo_action = self.actions_menu.addAction("")
        self.console_action = self.actions_menu.addAction("")
        self.console_action.setCheckable(True)
        self.history_action = self.actions_menu.addAction("")
        self.actions_menu.addSeparator()
        self.export_action = self.actions_menu.addAction("")
        self.actions_button.setMenu(self.actions_menu)

        self._apply_labels()
        self._refresh_state()

        # ------------------------------------------------------ connections
        self.copy_compact.clicked.connect(self.copy_button.click)
        self.edit_compact.toggled.connect(self.edit_button.setChecked)
        self.dry_run_compact.clicked.connect(self.dry_run_button.click)
        self.dry_run_action.triggered.connect(lambda _=False: self.dry_run_button.click())
        self.undo_action.triggered.connect(lambda _=False: self.undo_button.click())

        self.edit_button.toggled.connect(self._edit_toggled)
        self.copy_button.clicked.connect(self.copy_code)
        self.dry_run_button.clicked.connect(self.dryRunRequested.emit)
        self.undo_button.clicked.connect(self.undoRequested.emit)
        self.edit_action.toggled.connect(self.edit_button.setChecked)
        self.prompt_action.triggered.connect(self.editPromptRequested.emit)
        self.copy_action.triggered.connect(lambda _=False: self.copy_button.click())
        self.execute_action.triggered.connect(self._request_execute)
        self.console_action.toggled.connect(self.consoleToggleRequested.emit)
        self.history_action.triggered.connect(self.historyRequested.emit)
        self.export_action.triggered.connect(self.exportRequested.emit)
        self.run_button.clicked.connect(self._on_primary_clicked)
        self.code_edit.textChanged.connect(self._code_changed)

        self._shortcut_run_return = QShortcut(QKeySequence("Ctrl+Return"), self)
        self._shortcut_run_return.setContext(Qt.WidgetWithChildrenShortcut)
        self._shortcut_run_return.activated.connect(self._shortcut_execute)
        self._shortcut_run_enter = QShortcut(QKeySequence("Ctrl+Enter"), self)
        self._shortcut_run_enter.setContext(Qt.WidgetWithChildrenShortcut)
        self._shortcut_run_enter.activated.connect(self._shortcut_execute)
        self._shortcut_dry_return = QShortcut(QKeySequence("Ctrl+Shift+Return"), self)
        self._shortcut_dry_return.setContext(Qt.WidgetWithChildrenShortcut)
        self._shortcut_dry_return.activated.connect(self._shortcut_dry_run)
        self._shortcut_dry_enter = QShortcut(QKeySequence("Ctrl+Shift+Enter"), self)
        self._shortcut_dry_enter.setContext(Qt.WidgetWithChildrenShortcut)
        self._shortcut_dry_enter.activated.connect(self._shortcut_dry_run)
        self._shortcut_undo = QShortcut(QKeySequence("Ctrl+Z"), self)
        self._shortcut_undo.setContext(Qt.WidgetWithChildrenShortcut)
        self._shortcut_undo.activated.connect(self._shortcut_undo_run)

        self._edit_toggled(True)

    # ------------------------------------------------------------ labels
    @property
    def state(self):
        return self._state

    @property
    def state_count(self):
        return self._state_count

    def _glyph(self, text):
        parts = str(text or "").split(" ", 1)
        if len(parts) == 2 and any(ord(char) > 0x2000 for char in parts[0]):
            return parts[0]
        return str(text or "")

    def _apply_labels(self):
        t = self._translations
        self.edit_button.setText(t["button.edit"])
        self.copy_button.setText(t["button.copy"])
        self.dry_run_button.setText(t["button.dry_run"])
        self.undo_button.setText(t["button.undo"])
        self.edit_compact.setText(self._glyph(t["button.edit"]))
        self.edit_compact.setToolTip(t["button.edit"])
        self.copy_compact.setText(self._glyph(t["button.copy"]))
        self.copy_compact.setToolTip(t["button.copy"])
        self.dry_run_compact.setText(self._glyph(t["button.dry_run"]))
        self.dry_run_compact.setToolTip(t["button.dry_run"])
        self.edit_action.setText(t["button.edit"])
        self.prompt_action.setText(t["button.edit_prompt"])
        self.copy_action.setText(t["button.copy"])
        self.dry_run_action.setText(t["button.dry_run"] + "\tCtrl+Shift+Enter")
        self.execute_action.setText(t["button.run"] + "\tCtrl+Enter")
        self.undo_action.setText(t["button.undo"])
        self.console_action.setText(t["button.console"])
        self.history_action.setText(t["button.history"])
        self.export_action.setText(t["button.export"])
        self.footer_console_button.setText(t["button.console"])
        self.footer_console_button.setToolTip(t["tooltip.console"])
        self.footer_undo_button.setText(t["button.undo"])
        self.actions_button.setToolTip(t["tooltip.more"])
        self._update_mode_badge()
        self._update_undo_texts()

    def set_translations(self, translations):
        """Apply translated labels and refresh the state badge/primary."""
        merged = dict(self.DEFAULT_TRANSLATIONS)
        merged.update(translations or {})
        if "button.run" not in (translations or {}):
            merged["button.run"] = self._run_label
        self._translations = merged
        self._run_label = merged["button.run"]
        self._apply_labels()
        self._refresh_state()

    def set_labels(self, copy_label="", dry_run_label="", undo_label="", badge="", run_label=None, edit_label=None):
        t = self._translations
        if edit_label:
            t["button.edit"] = edit_label
        if copy_label:
            t["button.copy"] = copy_label
        if dry_run_label:
            t["button.dry_run"] = dry_run_label
        if undo_label:
            t["button.undo"] = undo_label
        if run_label:
            t["button.run"] = run_label
            self._run_label = run_label
        if badge:
            self.badge.setText(badge)
        self._apply_labels()
        self._refresh_state()
        return self

    def _update_mode_badge(self):
        editable = self.edit_button.isChecked()
        t = self._translations
        self.mode_badge.setText(t["badge.editable"] if editable else t["badge.readonly"])

    def _update_undo_texts(self):
        t = self._translations
        count = self._undo_count
        self.undo_action.setEnabled(count > 0 and self._state in ("executed", "error"))
        self.footer_undo_button.setVisible(count > 0 and self._state in ("executed", "error"))
        if count > 0:
            tooltip = t["tooltip.undo"].format(count=count)
            self.undo_action.setToolTip(tooltip)
            self.footer_undo_button.setToolTip(tooltip)

    # ------------------------------------------------------- state machine
    def _refresh_state(self):
        t = self._translations
        state = self._state
        count = self._state_count
        if self._state_badge_override is not None:
            badge_text = self._state_badge_override
        else:
            badge_text = t.get("state." + state, state).format(count=count)
        self.state_badge.setText(badge_text)
        self.state_badge.setProperty("state", state)
        style = self.state_badge.style()
        if style is not None:
            style.unpolish(self.state_badge)
            style.polish(self.state_badge)

        enabled = True
        if state in ("executed", "undone"):
            primary = t["button.new_query"]
        elif state == "error":
            primary = t["button.retry"]
        elif state in ("generating", "executing"):
            primary = t.get("state." + state, self._run_label).format(count=count)
            enabled = False
        else:
            primary = self._run_label
        self.run_button.setText(primary)
        self.run_button.setEnabled(enabled)

        running = state in ("executing", "generating")
        editable = self.edit_button.isChecked() and not running and state not in ("executed", "undone")
        self.code_edit.setReadOnly(not editable)
        if self.edit_compact.isChecked() != self.edit_button.isChecked():
            self.edit_compact.blockSignals(True)
            self.edit_compact.setChecked(self.edit_button.isChecked())
            self.edit_compact.blockSignals(False)
        self.dry_run_compact.setEnabled(not running)
        self.copy_compact.setEnabled(True)
        self.edit_compact.setEnabled(not running and state not in ("executed", "undone"))
        self.dry_run_action.setEnabled(state in ("ready", "dryrun_ok", "dryrun_warn"))
        self.execute_action.setEnabled(state in ("ready", "dryrun_ok", "dryrun_warn"))
        self.console_action.setEnabled(True)
        self.history_action.setEnabled(True)
        self.export_action.setEnabled(True)
        self.prompt_action.setEnabled(not running)
        self.footer_console_button.setVisible(state in ("executed", "error", "undone"))
        self._update_mode_badge()
        self._update_undo_texts()

    def set_state(self, state, count=0, badge=None):
        self._state = str(state or "ready")
        self._state_count = int(count or 0)
        self._state_badge_override = badge
        if self._state in ("executed", "undone"):
            self._executed = True
        elif self._state == "ready":
            self._executed = False
        self._refresh_state()

    def set_undo_available(self, count):
        self._undo_count = max(0, int(count or 0))
        self._refresh_state()

    def set_running(self, running, label=None):
        if running:
            if self._state != "executing":
                self._state_before_run = self._state
            self._state = "executing"
            self._state_badge_override = label
            self._refresh_state()
        else:
            if self._state == "executing":
                self._state = (
                    self._state_before_run if self._state_before_run not in ("executed", "undone") else "ready"
                )
                self._state_badge_override = None
                self._refresh_state()

    def mark_executing(self, label=None):
        self.set_running(True, label)

    def mark_executed(self, label=None, count=0):
        self._executed = True
        self._edit_label = None
        self.set_state("executed", count=count, badge=label)
        self.edit_button.blockSignals(True)
        self.edit_button.setChecked(False)
        self.edit_button.blockSignals(False)
        self.edit_compact.blockSignals(True)
        self.edit_compact.setChecked(False)
        self.edit_compact.blockSignals(False)
        self.edit_action.blockSignals(True)
        self.edit_action.setChecked(False)
        self.edit_action.blockSignals(False)
        self._refresh_state()
        self.editToggled.emit(False)

    def mark_error(self, label=None, count=0):
        self.set_state("error", count=count, badge=label)

    # ------------------------------------------------------- execution state
    def _edit_toggled(self, editable):
        if self.edit_action.isChecked() != bool(editable):
            self.edit_action.blockSignals(True)
            self.edit_action.setChecked(bool(editable))
            self.edit_action.blockSignals(False)
        if self.edit_compact.isChecked() != bool(editable):
            self.edit_compact.blockSignals(True)
            self.edit_compact.setChecked(bool(editable))
            self.edit_compact.blockSignals(False)
        if editable:
            self._executed = False
            if self._state in ("executed", "undone"):
                self.set_state("ready")
        self._refresh_state()
        self.editToggled.emit(bool(editable))

    def _code_changed(self):
        if self._state in ("executed", "undone", "error"):
            self._executed = False
            self.set_state("ready")
        self.codeChanged.emit()

    # -------------------------------------------------------------- actions
    def _request_execute(self):
        if self._state in ("ready", "dryrun_ok", "dryrun_warn", "error"):
            self.executeRequested.emit()

    def _on_primary_clicked(self):
        if self._state in ("executed", "undone"):
            self.newQueryRequested.emit()
        elif self._state == "error":
            self.retryRequested.emit()
        else:
            self.executeRequested.emit()

    def _shortcut_execute(self):
        if self._state in ("ready", "dryrun_ok", "dryrun_warn"):
            self.executeRequested.emit()

    def _shortcut_dry_run(self):
        if self._state in ("ready", "dryrun_ok", "dryrun_warn"):
            self.dryRunRequested.emit()

    def _shortcut_undo_run(self):
        focus = QApplication.focusWidget()
        if isinstance(focus, (QPlainTextEdit,)):
            return
        if self.undo_action.isEnabled():
            self.undo_button.click()

    def _show_editor_menu(self, pos):
        """Right-click inside the code editor: text editing actions only."""
        menu = QMenu(self)
        t = self._translations
        cursor = self.code_edit.textCursor()
        has_selection = cursor.hasSelection()
        copy_action = menu.addAction(t["editor.copy"])
        copy_action.setEnabled(has_selection)
        copy_action.triggered.connect(self.code_edit.copy)
        select_action = menu.addAction(t["editor.select_all"])
        select_action.triggered.connect(self.code_edit.selectAll)
        if has_selection:
            menu.addSeparator()
            dry_action = menu.addAction(t["editor.dry_run"])
            dry_action.triggered.connect(
                lambda _=False, text=cursor.selectedText().replace("\u2029", "\n"): self.dryRunSelectionRequested.emit(
                    text
                )
            )
        menu.addSeparator()
        run_action = menu.addAction(t["editor.run"])
        run_action.setEnabled(self._state in ("ready", "dryrun_ok", "dryrun_warn", "error"))
        run_action.triggered.connect(self._on_primary_clicked)
        menu.exec_(self.code_edit.mapToGlobal(pos))

    def code(self):
        return self.code_edit.toPlainText()

    def copy_code(self):
        QApplication.clipboard().setText(self.code())
        self.copied.emit()

    def set_code(self, code):
        self.code_edit.setPlainText(code)

    def set_theme(self, theme):
        self.highlighter.set_theme(theme)
