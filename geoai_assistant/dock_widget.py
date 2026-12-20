"""Chat-style dock: conversation on the left, code panel on the right."""

import random
import traceback
from datetime import datetime

from qgis.PyQt.QtCore import QEvent, Qt, QTimer, pyqtSignal
from qgis.PyQt.QtGui import QKeySequence
from qgis.PyQt.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QShortcut,
    QSizePolicy,
    QSplitter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import settings as settings_module
from .activity_bar import ActivityBar, capitalize_first
from .axo_pet import AxoPet
from .chat_history import ChatHistoryStore
from .chat_widgets import ChatBubble, CodeCard
from .clarify import clarifications_for, is_small_talk
from .context import collect_context, format_context
from .executor import created_layer_ids, dry_run, execute_code, runtime_hint, undo_layers
from .i18n import LANGUAGES, current_language, tr
from .llm_client import LLMClient
from .memory import ConversationMemory, project_memory_path
from .personality import PersonalityManager, get_profile
from .prompts import get_presets
from .qgis_catalog import qgis_version
from .qgis_preflight import count_issues
from .settings import get_settings, setting
from .settings_dialog import SettingsDialog
from .theme import apply_theme
from .welcome_dialog import WelcomeDialog
from .worker import GenerationThread

COMPACT_WIDTH = 660
INPUT_HEIGHT = 64
SIDE_WIDTH = 270
AXO_WIDE = 96
AXO_COMPACT = 64
IDLE_CYCLE = ("idle", "happy", "sleepy", "surprised", "welcome")
IDLE_INTERVAL_MS = 5000


def is_compact(width):
    """True when the dock is too narrow for the side panel."""
    return width < COMPACT_WIDTH


def _clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()


class ElidedLabel(QLabel):
    """QLabel that shortens long text with an ellipsis instead of widening."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full_text = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(24)
        self.setText(text)

    def full_text(self):
        return self._full_text

    def setText(self, text):
        self._full_text = str(text or "")
        self._apply_elide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_elide()

    def _apply_elide(self):
        width = max(1, self.width() - 2)
        elided = self.fontMetrics().elidedText(self._full_text, Qt.ElideRight, width)
        super().setText(elided)


class ClickableFrame(QFrame):
    """Frame that emits ``clicked`` when released with the left button."""

    clicked = pyqtSignal()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class GeoAIDockWidget(QDockWidget):
    def __init__(self, iface, parent=None):
        super().__init__("AXOLOTE_GeoAI Assistant", parent)
        self.iface = iface
        self.setObjectName("AXOLOTEGeoAIAssistantDock")
        self._language = current_language()
        self._title_full = ""
        self.personality = PersonalityManager()
        self.personality.personalityChanged.connect(self._personality_changed)
        self._thread = None
        self._stale_threads = []
        self._client = None
        self._request_id = 0
        self._busy = False
        self._last_result = None
        self._history = []
        self._code_card = None
        self._code_row = None
        self._compact = None
        self._last_instruction = ""
        self._last_created_layers = []
        self._context = {}
        self._pending_clarifications = []  # List of dicts: {question, options, answer}
        self._pending_instruction = ""
        self._pending_answers = []
        self._pending_clarification = None
        self._clarify_option_buttons = []
        self._clarify_from_model = False
        self._code_report = []
        self._last_error_for_retry = ""
        self._splitter_initialized = False
        self.memory = ConversationMemory(project_path=project_memory_path())
        self.chat_history = ChatHistoryStore()
        self._current_chat_id = None
        self._restoring_chat = False
        self._history_panel_visible = False
        self._layout_mode_change_in_progress = False
        self._idle_index = 1
        self._idle_timer = QTimer(self)
        self._idle_timer.setInterval(IDLE_INTERVAL_MS)
        self._idle_timer.timeout.connect(self._tick_idle)
        self._idle_timer.start()
        self.setMinimumWidth(340)
        self.resize(780, 700)

        root = QWidget()
        self.setWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(8, 6, 8, 8)
        root_layout.setSpacing(0)
        # Splitter: chat on the left, resizable code panel on the right
        self.splitter = QSplitter(Qt.Horizontal, root)
        self.splitter.setObjectName("chatSplitter")
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 3)
        self.splitter.setStretchFactor(2, 2)
        self.splitter.setSizes([0, 500, 260])
        self.splitter.setHandleWidth(6)
        self.splitter.splitterMoved.connect(lambda pos, index: self._on_splitter_moved(pos, index))
        root_layout.addWidget(self.splitter)
        self.root_layout = self.splitter

        self.history_panel = self._build_history_panel()
        self.splitter.insertWidget(0, self.history_panel)
        self.history_panel.hide()

        self.main_panel = QWidget()
        self.main_panel.setObjectName("chatMain")
        layout = QVBoxLayout(self.main_panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.root_layout.addWidget(self.main_panel)

        # -------------------------------------------------------- AXO avatar
        self.avatar_box = QFrame()
        self.avatar_box.setObjectName("chatAvatarBox")
        avatar_layout = QVBoxLayout(self.avatar_box)
        avatar_layout.setContentsMargins(6, 4, 6, 6)
        avatar_layout.setSpacing(2)
        led_row = QHBoxLayout()
        led_row.setContentsMargins(0, 0, 0, 0)
        led_row.addStretch(1)
        self.led = QLabel("●")
        self.led.setObjectName("chatLed")
        led_row.addWidget(self.led)
        avatar_layout.addLayout(led_row)
        self.axo = AxoPet(parent=self.avatar_box, size=AXO_WIDE)
        self.axo.set_language(self._language)
        avatar_layout.addWidget(self.axo, alignment=Qt.AlignHCenter)

        # ------------------------------------------------------------- header
        self.header = QHBoxLayout()
        self.header.setSpacing(6)
        self.avatar_slot = QHBoxLayout()
        self.header.addLayout(self.avatar_slot)
        title_box = QVBoxLayout()
        title_box.setSpacing(3)
        self.title = QLabel()
        self.title.setObjectName("chatTitle")
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.title.setMinimumWidth(0)
        title_box.addWidget(self.title)
        # Profile + memory: in compact mode they live here, next to AXO;
        # in wide mode the profile moves to the top-left of the code panel
        # and the memory label is hidden.
        self.info_box = QWidget()
        self.info_box.setObjectName("chatInfoBox")
        self.info_layout = QHBoxLayout(self.info_box)
        self.info_layout.setContentsMargins(0, 0, 0, 0)
        self.info_layout.setSpacing(8)
        self.profile_label = QLabel()
        self.profile_label.setObjectName("chatProfile")
        self.memory_label = QLabel()
        self.memory_label.setObjectName("chatMemory")
        self.info_layout.addWidget(self.profile_label)
        self.info_layout.addWidget(self.memory_label)
        self.info_layout.addStretch(1)
        title_box.addWidget(self.info_box)
        self.header.addLayout(title_box, 1)

        # History button: toggles the left drawer with saved chats.
        self.history_button = QToolButton()
        self.history_button.setObjectName("chatMenuButton")
        self.history_button.setPopupMode(QToolButton.DelayedPopup)
        self.history_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.history_button.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.history_button.setText("💬")
        self.history_button.setCheckable(True)
        self.history_button.clicked.connect(self._toggle_history_panel)
        self.header.addWidget(self.history_button, 0)

        layout.addLayout(self.header)

        # Thin divider separating the title from the conversation.
        self.header_divider = QFrame()
        self.header_divider.setObjectName("chatDivider")
        self.header_divider.setFrameShape(QFrame.HLine)
        self.header_divider.setFixedHeight(1)
        self.header_divider.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout.addWidget(self.header_divider)

        # --------------------------------------------------------------- chat
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setObjectName("chatScroll")
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.chat_container = QWidget()
        self.chat_container.setObjectName("chatContainer")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(2, 2, 2, 2)
        self.chat_layout.setSpacing(8)
        self.chat_layout.addStretch(1)
        self.chat_scroll.setWidget(self.chat_container)
        layout.addWidget(self.chat_scroll, 1)

        # ------------------------------------------------ status label
        self.activity = ActivityBar()
        layout.addWidget(self.activity)

        self.status = QLabel()
        self.status.setObjectName("chatStatus")
        layout.addWidget(self.status, 0, Qt.AlignHCenter)

        # ------------------------------------------------ execution console
        self.console_box = QWidget()
        self.console_box.setObjectName("chatConsoleBox")
        console_layout = QVBoxLayout(self.console_box)
        console_layout.setContentsMargins(0, 0, 0, 0)
        console_layout.setSpacing(4)
        console_header = QHBoxLayout()
        console_header.setSpacing(4)
        self.console_title = QLabel()
        self.console_title.setObjectName("chatConsoleTitle")
        console_header.addWidget(self.console_title, 1)
        self.console_clear_button = QPushButton()
        self.console_clear_button.setObjectName("chatMemoryButton")
        self.console_clear_button.clicked.connect(self._clear_console)
        console_header.addWidget(self.console_clear_button, 0)
        self.console_copy_button = QPushButton()
        self.console_copy_button.setObjectName("chatMemoryButton")
        self.console_copy_button.clicked.connect(self._copy_console)
        console_header.addWidget(self.console_copy_button, 0)
        console_layout.addLayout(console_header)
        self.console = QPlainTextEdit()
        self.console.setObjectName("chatConsole")
        self.console.setReadOnly(True)
        self.console.setMaximumBlockCount(2000)
        self.console.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.console.setFixedHeight(130)
        console_layout.addWidget(self.console)
        self.console_box.hide()
        layout.addWidget(self.console_box)

        # -------------------------------------------- clarification prompt
        self.clarify_box = QFrame()
        self.clarify_box.setObjectName("chatClarify")
        clarify_layout = QVBoxLayout(self.clarify_box)
        clarify_layout.setContentsMargins(8, 6, 8, 6)
        clarify_layout.setSpacing(6)
        self.clarify_label = QLabel()
        self.clarify_label.setObjectName("chatClarifyLabel")
        self.clarify_label.setWordWrap(True)
        clarify_layout.addWidget(self.clarify_label)
        self.clarify_hint = QLabel()
        self.clarify_hint.setObjectName("chatClarifyHint")
        self.clarify_hint.setWordWrap(True)
        self.clarify_hint.hide()
        clarify_layout.addWidget(self.clarify_hint)

        # One clickable button per suggested answer.
        self.clarify_options = QWidget()
        self.clarify_options.setObjectName("chatClarifyOptions")
        self.clarify_options_layout = QGridLayout(self.clarify_options)
        self.clarify_options_layout.setContentsMargins(0, 0, 0, 0)
        self.clarify_options_layout.setSpacing(4)
        clarify_layout.addWidget(self.clarify_options)

        # Free-text answer + Responder.
        clarify_answer_row = QHBoxLayout()
        clarify_answer_row.setSpacing(4)
        self.clarify_input = QLineEdit()
        self.clarify_input.setObjectName("chatClarifyInput")
        self.clarify_input.returnPressed.connect(self._answer_clarification)
        clarify_answer_row.addWidget(self.clarify_input, 1)
        self.clarify_answer_button = QPushButton()
        self.clarify_answer_button.setObjectName("chatClarifyAnswer")
        self.clarify_answer_button.clicked.connect(self._answer_clarification)
        clarify_answer_row.addWidget(self.clarify_answer_button, 0)
        clarify_layout.addLayout(clarify_answer_row)

        # Escape hatches so the flow never gets stuck waiting for an answer.
        clarify_actions_row = QHBoxLayout()
        clarify_actions_row.setSpacing(4)
        clarify_actions_row.addStretch(1)
        self.clarify_skip_button = QPushButton()
        self.clarify_skip_button.setObjectName("chatClarifySkip")
        self.clarify_skip_button.clicked.connect(self._skip_clarifications)
        clarify_actions_row.addWidget(self.clarify_skip_button, 0)
        self.clarify_cancel_button = QPushButton()
        self.clarify_cancel_button.setObjectName("chatClarifyCancel")
        self.clarify_cancel_button.clicked.connect(self._cancel_clarifications)
        clarify_actions_row.addWidget(self.clarify_cancel_button, 0)
        clarify_layout.addLayout(clarify_actions_row)

        self.clarify_box.hide()
        layout.addWidget(self.clarify_box)

        input_row = QHBoxLayout()
        input_row.setSpacing(6)
        self.prompt_edit = QPlainTextEdit()
        self.prompt_edit.setObjectName("chatInput")
        self.prompt_edit.setFixedHeight(INPUT_HEIGHT)
        self.prompt_edit.installEventFilter(self)
        input_row.addWidget(self.prompt_edit, 1)
        self.send_button = QPushButton()
        self.send_button.setObjectName("chatSendButton")
        self.send_button.clicked.connect(self._send_or_stop)
        input_row.addWidget(self.send_button)
        layout.addLayout(input_row)

        for sequence in ("Ctrl+Return", "Ctrl+Enter"):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(self._send_or_stop)
            setattr(self, "_shortcut_" + sequence.replace("+", "_"), shortcut)
        self._escape_shortcut = QShortcut(QKeySequence(Qt.Key_Escape), self)
        self._escape_shortcut.activated.connect(self._escape_pressed)

        # --------------------------------------------------------- side panel
        self.side_panel = QWidget()
        self.side_panel.setObjectName("chatSide")
        self.side_panel.setMinimumWidth(180)  # draggable via the splitter (no max)
        self.side_layout = QVBoxLayout(self.side_panel)
        self.side_layout.setContentsMargins(6, 4, 6, 4)
        self.side_layout.setSpacing(8)
        self.axo_caption = QLabel()
        self.axo_caption.setObjectName("chatSideCaption")
        self.axo_caption.setWordWrap(True)
        self.axo_caption.setAlignment(Qt.AlignHCenter)
        self.side_layout.addWidget(self.avatar_box, alignment=Qt.AlignHCenter)
        self.side_layout.addWidget(self.axo_caption)
        self.code_host = QWidget()
        self.code_host_layout = QVBoxLayout(self.code_host)
        self.code_host_layout.setContentsMargins(0, 0, 0, 0)
        self.code_host_layout.setSpacing(6)
        self.side_layout.addWidget(self.code_host, 1)
        self.code_placeholder = QLabel()
        self.code_placeholder.setObjectName("chatSidePlaceholder")
        self.code_placeholder.setWordWrap(True)
        self.code_placeholder.setAlignment(Qt.AlignCenter)
        self.code_host_layout.addWidget(self.code_placeholder)
        self.root_layout.addWidget(self.side_panel)

        self._build_initial_chat()
        self._thinking_timer = QTimer(self)
        self._thinking_timer.setInterval(2000)
        self._thinking_timer.timeout.connect(self._rotate_thinking)
        self._retranslate()
        self._refresh_memory_ui()
        self._personality_changed(self.personality.active)
        self.apply_current_theme(str(setting("ui/theme")))
        self._apply_layout_mode(is_compact(self.width()))

    # ------------------------------------------------------------ history
    def _build_history_panel(self):
        panel = QFrame()
        panel.setObjectName("chatHistoryPanel")
        panel.setMinimumWidth(220)
        panel.setMaximumWidth(360)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(4)
        self.history_title = QLabel(tr("dock.history.title", self._language))
        self.history_title.setObjectName("chatHistoryTitle")
        header.addWidget(self.history_title, 1)
        self.history_close_button = QToolButton()
        self.history_close_button.setObjectName("chatHistoryClose")
        self.history_close_button.setText("✕")
        self.history_close_button.clicked.connect(lambda: self._set_history_panel_visible(False))
        header.addWidget(self.history_close_button, 0)
        layout.addLayout(header)

        self.history_new_button = QPushButton(tr("dock.history.new", self._language))
        self.history_new_button.setObjectName("chatNewButton")
        self.history_new_button.clicked.connect(self.new_chat)
        layout.addWidget(self.history_new_button)

        self.history_scroll = QScrollArea()
        self.history_scroll.setObjectName("chatHistoryScroll")
        self.history_scroll.setWidgetResizable(True)
        self.history_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.history_list_container = QWidget()
        self.history_list_container.setObjectName("chatHistoryList")
        self.history_list_layout = QVBoxLayout(self.history_list_container)
        self.history_list_layout.setContentsMargins(0, 0, 0, 0)
        self.history_list_layout.setSpacing(4)
        self.history_list_layout.addStretch(1)
        self.history_scroll.setWidget(self.history_list_container)
        layout.addWidget(self.history_scroll, 1)

        # Footer: gear menu pinned at the very bottom of the drawer.
        footer_divider = QFrame()
        footer_divider.setObjectName("chatDivider")
        footer_divider.setFrameShape(QFrame.HLine)
        footer_divider.setFixedHeight(1)
        layout.addWidget(footer_divider)
        footer = QHBoxLayout()
        footer.setSpacing(4)
        footer.addStretch(1)
        self.gear_button = QToolButton()
        self.gear_button.setObjectName("chatMenuButton")
        self.gear_button.setPopupMode(QToolButton.InstantPopup)
        self.gear_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.gear_button.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.gear_button.setText("⚙")
        self.gear_menu = QMenu(self.gear_button)
        self.gear_save_action = self.gear_menu.addAction("")
        self.gear_save_action.triggered.connect(self.save_memory_to_project)
        self.gear_memory_clear_action = self.gear_menu.addAction("")
        self.gear_memory_clear_action.triggered.connect(self.clear_memory)
        self.gear_console_action = self.gear_menu.addAction("")
        self.gear_console_action.triggered.connect(self._toggle_console)
        self.gear_menu.addSeparator()
        self.gear_settings_action = self.gear_menu.addAction("")
        self.gear_settings_action.triggered.connect(self.open_settings)
        self.gear_button.setMenu(self.gear_menu)
        footer.addWidget(self.gear_button, 0)
        layout.addLayout(footer)
        return panel

    def _toggle_history_panel(self, checked=None):
        if checked is None:
            show = not self._history_panel_visible
        else:
            show = bool(checked)
        self._set_history_panel_visible(show)

    def _set_history_panel_visible(self, show):
        show = bool(show)
        self._history_panel_visible = show
        
        # Guard to prevent recursive calls and uncontrolled expansion
        if getattr(self, '_setting_history_panel_visible', False):
            return
        self._setting_history_panel_visible = True
        try:
            self.history_button.setChecked(show)
            if show:
                self._refresh_history_panel()
                if self._compact:
                    self.history_panel.setMinimumWidth(0)
                    self.history_panel.setMaximumWidth(16777215)
                    self.main_panel.hide()
                    self.history_panel.show()
                    total = max(self.splitter.width(), 220)
                    self.splitter.setSizes([total, 0, 0])
                else:
                    self.main_panel.show()
                    self.history_panel.setMinimumWidth(220)
                    self.history_panel.setMaximumWidth(360)
                    self.history_panel.show()
                    total = max(self.splitter.width(), 320)
                    side = self.side_panel.width() if self.side_panel.isVisible() else 0
                    hist = min(300, max(220, int(total * 0.34)))
                    chat = max(120, total - hist - side - 12)
                    self.splitter.setSizes([hist, chat, side])
                    # Apply limits to ensure valid sizes
                    QTimer.singleShot(0, lambda: self._on_splitter_moved(0))
            else:
                self.history_panel.hide()
                if self._compact:
                    self.main_panel.show()
                    total = max(self.splitter.width(), 220)
                    self.splitter.setSizes([0, total, 0])
                else:
                    total = max(self.splitter.width(), 320)
                    side = self.side_panel.width() if self.side_panel.isVisible() else 0
                    self.splitter.setSizes([0, max(1, total - side), side])
                    # Apply limits to ensure valid sizes
                    QTimer.singleShot(0, lambda: self._on_splitter_moved(0))
        finally:
            self._setting_history_panel_visible = False

    def _refresh_history_panel(self):
        while self.history_list_layout.count():
            item = self.history_list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.history_title.setText(tr("dock.history.title", self._language))
        self.history_new_button.setText(tr("dock.history.new", self._language))
        chats = self.chat_history.sorted_chats()
        if not chats:
            empty = QLabel(tr("dock.history.empty", self._language))
            empty.setObjectName("chatHistoryEmpty")
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignCenter)
            self.history_list_layout.addWidget(empty)
        else:
            for chat in chats:
                self.history_list_layout.addWidget(self._history_entry(chat))
        self.history_list_layout.addStretch(1)

    def _history_entry(self, chat):
        chat_id = chat["id"]
        title = chat.get("titulo") or tr("dock.history.untitled", self._language)
        messages = chat.get("mensajes") or []
        if messages:
            last = " ".join(str(messages[-1].get("text") or "").split())
            preview = last[:70] + ("…" if len(last) > 70 else "")
        else:
            preview = tr("dock.history.no_preview", self._language)
        when = str(chat.get("actualizado") or "").replace("T", " ")[:16]

        item = ClickableFrame()
        item.setObjectName("chatHistoryItem")
        item.setProperty("active", chat_id == self._current_chat_id)
        item.setCursor(Qt.PointingHandCursor)
        item.setToolTip(f"{title}\n{tr('dock.history.open', self._language)}")
        row = QHBoxLayout(item)
        row.setContentsMargins(6, 4, 2, 4)
        row.setSpacing(4)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        title_label = ElidedLabel(title)
        title_label.setObjectName("chatHistoryItemTitle")
        title_label.setToolTip(title)
        preview_label = ElidedLabel(preview)
        preview_label.setObjectName("chatHistoryItemPreview")
        preview_label.setToolTip(preview)
        meta_label = QLabel(when)
        meta_label.setObjectName("chatHistoryItemMeta")
        text_col.addWidget(title_label)
        text_col.addWidget(preview_label)
        text_col.addWidget(meta_label)
        row.addLayout(text_col, 1)

        more_button = QToolButton()
        more_button.setObjectName("chatHistoryMore")
        more_button.setText("⋮")
        more_button.setPopupMode(QToolButton.InstantPopup)
        more_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        more_button.setFixedSize(22, 22)
        menu = QMenu(more_button)
        open_action = menu.addAction(tr("dock.history.open", self._language))
        open_action.triggered.connect(lambda _=False, cid=chat_id: self.open_chat(cid))
        rename_action = menu.addAction(tr("dock.history.rename", self._language))
        rename_action.triggered.connect(lambda _=False, cid=chat_id: self._rename_chat(cid))
        delete_action = menu.addAction(tr("dock.history.delete", self._language))
        delete_action.triggered.connect(lambda _=False, cid=chat_id, t=title: self._delete_chat(cid, t))
        more_button.setMenu(menu)
        row.addWidget(more_button, 0, Qt.AlignTop)

        item.clicked.connect(lambda cid=chat_id: self.open_chat(cid))
        item.setContextMenuPolicy(Qt.CustomContextMenu)
        item.customContextMenuRequested.connect(lambda pos, m=menu, w=item: m.exec_(w.mapToGlobal(pos)))
        return item

    def _rename_chat(self, chat_id):
        chat = self.chat_history.get(chat_id)
        if chat is None:
            return
        current = chat.get("titulo") or ""
        title, ok = QInputDialog.getText(
            self,
            tr("dock.history.rename_title", self._language),
            tr("dock.history.rename_label", self._language),
            text=current,
        )
        if ok and str(title).strip():
            self.chat_history.rename(chat_id, str(title).strip())
            self._refresh_history_panel()

    def _delete_chat(self, chat_id, title):
        answer = QMessageBox.question(
            self,
            tr("dock.history.delete_title", self._language),
            tr("dock.history.delete_text", self._language, title=title),
        )
        if answer != QMessageBox.Yes:
            return
        was_current = chat_id == self._current_chat_id
        self.chat_history.delete(chat_id)
        if was_current:
            self._current_chat_id = None
            self.new_chat()
        else:
            self._refresh_history_panel()

    def _ensure_current_chat(self):
        if self._current_chat_id and self.chat_history.get(self._current_chat_id) is not None:
            return self._current_chat_id
        chat = self.chat_history.new_chat("")
        self._current_chat_id = chat["id"]
        return self._current_chat_id

    def _record_history_message(self, author, text, role):
        if self._restoring_chat:
            return
        text = str(text or "").strip()
        if not text:
            return
        chat_id = self._ensure_current_chat()
        self.chat_history.add_message(chat_id, role, author, text)
        if self._history_panel_visible:
            self._refresh_history_panel()

    def _sync_history_turns(self):
        if self._restoring_chat or not self._current_chat_id:
            return
        if self.chat_history.get(self._current_chat_id) is None:
            return
        import copy

        self.chat_history.set_turns(self._current_chat_id, copy.deepcopy(self.memory.turns))

    def _clear_chat_ui(self):
        for index in range(self.chat_layout.count()):
            item = self.chat_layout.itemAt(index)
            widget = item.widget() if item is not None else None
            if widget is not None:
                self.chat_layout.removeWidget(widget)
                widget.setParent(None)
                widget.deleteLater()
        if self._code_card is not None:
            self._code_card.setParent(None)
            self._code_card.deleteLater()
        self._code_card = None
        self._code_row = None
        self._code_report = []
        self._last_error_for_retry = ""
        self._pending_clarification = None
        self._clarify_option_buttons = []
        self.clarify_box.hide()
        hint = getattr(self, "clarify_hint", None)
        if hint is not None:
            hint.hide()
        self.code_placeholder.show()

    def _show_greeting(self):
        self._greeting = ChatBubble(tr("dock.chat.axo", self._language), "", role="assistant")
        self._insert_chat_widget(self._greeting, "assistant")
        self._greeting.set_text(tr("dock.chat.greeting", self._language))

    def new_chat(self):
        """Start a fresh conversation, keeping the current one saved."""
        self._sync_history_turns()
        self.chat_history.save()
        current = self.chat_history.get(self._current_chat_id) if self._current_chat_id else None
        if current is not None and not current.get("mensajes") and not current.get("turnos"):
            # Reuse an already empty chat instead of piling up untitled ones.
            self._current_chat_id = current["id"]
        else:
            chat = self.chat_history.new_chat("")
            self._current_chat_id = chat["id"]
        self._restoring_chat = True
        try:
            self._clear_chat_ui()
            self._show_greeting()
        finally:
            self._restoring_chat = False
        self.memory.clear()
        self._pending_clarifications = []
        self._pending_instruction = ""
        self._pending_answers = []
        self._pending_clarification = None
        self._clarify_from_model = False
        self.clarify_box.hide()
        hint = getattr(self, "clarify_hint", None)
        if hint is not None:
            hint.hide()
        self.activity.stop()
        self._set_caption(tr("dock.chat.side_caption", self._language))
        self.status.setText("")
        self._refresh_memory_ui()
        self._refresh_history_panel()

    def open_chat(self, chat_id):
        """Load a saved chat and continue the conversation from its memory."""
        chat = self.chat_history.get(chat_id)
        if chat is None:
            return
        if chat_id == self._current_chat_id:
            if self._compact:
                self._set_history_panel_visible(False)
            return
        import copy

        self._sync_history_turns()
        self.chat_history.save()
        self._current_chat_id = chat_id
        self._restoring_chat = True
        try:
            self._clear_chat_ui()
            self.memory.turns = copy.deepcopy(chat.get("turnos") or [])
            messages = chat.get("mensajes") or []
            if not messages:
                self._show_greeting()
            for message in messages:
                author = message.get("author") or tr("dock.chat.axo", self._language)
                role = "user" if message.get("role") == "user" else "assistant"
                self._add_bubble(author, str(message.get("text") or ""), role)
        finally:
            self._restoring_chat = False
        self.memory.save()
        self._refresh_memory_ui()
        self._refresh_history_panel()
        self._scroll_to_bottom()
        self.status.setText("")
        if self._compact:
            self._set_history_panel_visible(False)

    # ------------------------------------------------------------- initial UI
    def _build_initial_chat(self):
        self._context = collect_context(self.iface) if self.iface is not None else {}
        self._greeting = ChatBubble("AXO", "", role="assistant")
        self._insert_chat_widget(self._greeting, "assistant")

    def _insert_widget(self, widget, alignment=None):
        if alignment is None:
            self.chat_layout.insertWidget(self.chat_layout.count() - 1, widget)
        else:
            self.chat_layout.insertWidget(self.chat_layout.count() - 1, widget, 0, alignment)
        QTimer.singleShot(0, self._scroll_to_bottom)
        QTimer.singleShot(80, self._scroll_to_bottom)

    def _insert_chat_widget(self, widget, role="assistant"):
        row = QWidget()
        row.setObjectName("chatRow")
        row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(0)
        # Stretch the bubble so the text uses full width and wraps into lines
        row_layout.addWidget(widget, 1)
        self._insert_widget(row)
        return row

    def _scroll_to_bottom(self):
        self.chat_layout.activate()
        bar = self.chat_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _add_bubble(self, author, text, role="assistant"):
        bubble = ChatBubble(author, text, role)
        self._insert_chat_widget(bubble, role)
        self._record_history_message(author, text, role)
        self._scroll_to_bottom()
        return bubble

    # -------------------------------------------------------- layout mode
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_layout_mode(is_compact(self.width()))

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_layout_mode(is_compact(self.width()))
        if not self._splitter_initialized:
            self._splitter_initialized = True
            QTimer.singleShot(0, self._apply_initial_split)

    def _apply_initial_split(self):
        """Give the code panel ~32% of the width on first show, so the chat
        keeps the larger share (the user can drag the handle afterwards)."""
        if not hasattr(self, "splitter"):
            return
        total = self.splitter.width()
        if total <= 0:
            return
        side = max(200, int(total * 0.32))
        self.splitter.setSizes([0, max(1, total - side), side])

    def _on_splitter_moved(self, pos, index=None):
        """Handle splitter movement to enforce limits on panel sizes.

        Args:
            pos: Current position of the splitter handle.
            index: Index of the splitter handle (0, 1, or 2).
        """
        if self._compact:
            # In compact mode, only the chat panel (index 1) is visible
            return

        total = self.splitter.width()
        if total <= 0:
            return

        sizes = self.splitter.sizes()
        hist, chat, side = sizes

        # Enforce minimum widths
        min_hist = 220
        min_chat = 120
        min_side = 180

        # Enforce maximum widths (80% of total)
        max_hist = int(total * 0.4)
        max_chat = int(total * 0.6)
        max_side = int(total * 0.5)

        # Clamp sizes to valid range
        hist = max(min_hist, min(hist, max_hist))
        chat = max(min_chat, min(chat, max_chat))
        side = max(min_side, min(side, max_side))

        # Ensure total doesn't exceed available space
        total_clamped = hist + chat + side
        if total_clamped > total:
            # Distribute the excess proportionally
            scale = total / total_clamped
            hist = int(hist * scale)
            chat = int(chat * scale)
            side = int(side * scale)

        self.splitter.setSizes([hist, chat, side])

    def _apply_layout_mode(self, compact):
        # Guard to prevent recursive layout mode changes
        if getattr(self, '_layout_mode_change_in_progress', False):
            return
        self._layout_mode_change_in_progress = True
        try:
            if compact == self._compact:
                return
            self._compact = compact
            self._update_title()
            if compact:
                self.side_panel.hide()
                self.side_layout.removeWidget(self.avatar_box)
                self.avatar_slot.addWidget(self.avatar_box)
                self.side_layout.removeWidget(self.profile_label)
                self.info_layout.insertWidget(0, self.profile_label)
                self.info_box.show()
                self.memory_label.show()
                self.axo.set_size(AXO_COMPACT)
                if self._code_card is not None:
                    self.code_host_layout.removeWidget(self._code_card)
                    self._code_card.setParent(None)
                    self._code_row = self._insert_chat_widget(self._code_card, "assistant")
            else:
                self.side_panel.show()
                self.avatar_slot.removeWidget(self.avatar_box)
                self.side_layout.insertWidget(0, self.avatar_box, alignment=Qt.AlignHCenter)
                self.info_layout.removeWidget(self.profile_label)
                self.side_layout.insertWidget(0, self.profile_label, alignment=Qt.AlignLeft)
                self.info_box.hide()
                self.memory_label.hide()
                self.axo.set_size(AXO_WIDE)
                if self._code_card is not None:
                    if self._code_row is not None:
                        self.chat_layout.removeWidget(self._code_row)
                        self._code_row.layout().removeWidget(self._code_card)
                        self._code_row.deleteLater()
                        self._code_row = None
                    self._code_card.setParent(None)
                    self.code_host_layout.addWidget(self._code_card, 1)
            self._refresh_profile_ui()
            self._refresh_memory_ui()
            if self._history_panel_visible:
                self._set_history_panel_visible(True)
        finally:
            self._layout_mode_change_in_progress = False

    def _place_code_card(self, card):
        if self._compact:
            self._code_row = self._insert_chat_widget(card, "assistant")
        else:
            self.code_placeholder.hide()
            self.code_host_layout.addWidget(card, 1)

    def _set_caption(self, text):
        self.axo_caption.setText(text)

    def _update_title(self):
        """Keep the title readable: short 'AXOLOTE' when the dock is narrow."""
        if self._compact:
            self.title.setText("AXOLOTE")
            self.title.setMinimumWidth(70)
        else:
            self.title.setText(self._title_full)
            self.title.setMinimumWidth(0)

    # ------------------------------------------------------------- console
    def _toggle_console(self):
        self.console_box.setVisible(not self.console_box.isVisible())

    def _show_console(self):
        self.console_box.show()

    def _clear_console(self):
        self.console.clear()

    def _copy_console(self):
        QApplication.clipboard().setText(self.console.toPlainText())
        self.status.setText(tr("dock.copy.done", self._language))

    def _append_console(self, text):
        text = str(text or "").rstrip()
        if not text:
            return
        self.console.appendPlainText(text)
        bar = self.console.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _append_execution_output(self, namespace):
        stdout = str((namespace or {}).get("_geoai_stdout") or "").strip()
        stderr = str((namespace or {}).get("_geoai_stderr") or "").strip()
        trace = str((namespace or {}).get("_geoai_traceback") or "").strip()
        if stdout:
            self._append_console(tr("dock.console.stdout", self._language))
            self._append_console(stdout)
        if stderr:
            self._append_console(tr("dock.console.stderr", self._language))
            self._append_console(stderr)
        if trace:
            self._append_console(trace)
        if not (stdout or stderr or trace):
            self._append_console(tr("dock.console.empty", self._language))

    # ------------------------------------------------------------ language
    def apply_language(self, language, persist=False):
        if language not in LANGUAGES:
            return
        self._language = language
        if persist:
            get_settings().setValue("ui/language", language)
            get_settings().sync()
        self.axo.set_language(language)
        self._retranslate()
        self._refresh_memory_ui()
        self._personality_changed(self.personality.active)

    def _retranslate(self):
        language = self._language
        self.title.setText(tr("dock.chat.title", language))
        self._title_full = tr("dock.chat.title", language)
        self._update_title()
        self.gear_button.setToolTip(tr("dock.gear.tooltip", language))
        self.gear_button.setText("⚙")
        self.history_button.setToolTip(tr("dock.history.tooltip", language))
        self.history_button.setText("💬")
        self.history_close_button.setToolTip(tr("dock.history.close_tooltip", language))
        self.send_button.setText(tr("dock.button.stop" if self._busy else "dock.button.send", language))
        self._sync_send_button_size()
        self.prompt_edit.setPlaceholderText(tr("dock.prompt_placeholder", language))
        self.console_title.setText(tr("dock.console.title", language))
        self.console_clear_button.setText(tr("dock.console.clear", language))
        self.console_copy_button.setText(tr("dock.console.copy", language))
        self.console.setPlaceholderText(tr("dock.console.placeholder", language))
        self.gear_save_action.setText(tr("dock.memory.save", language))
        self.gear_memory_clear_action.setText(tr("dock.memory.clear", language))
        self.gear_console_action.setText(tr("dock.console.toggle", language))
        self.gear_settings_action.setText(tr("dock.settings.title", language))
        self.clarify_input.setPlaceholderText(tr("dock.clarify.answer_placeholder", language))
        self.clarify_answer_button.setText(tr("dock.clarify.answer", language))
        self.clarify_skip_button.setText(tr("dock.clarify.generate_anyway", language))
        self.clarify_cancel_button.setText(tr("dock.clarify.cancel", language))
        self._update_clarify_hint()
        self.code_placeholder.setText(tr("dock.chat.code_placeholder", language))
        self._greeting.set_author(tr("dock.chat.axo", language))
        self._greeting.set_text(tr("dock.chat.greeting", language))
        if self._code_card is not None:
            card = self._code_card
            card.set_translations(self._card_translations())
            card.badge.setText(self._card_verification_text())
            if card.state in ("executed", "error", "undone", "dryrun_ok", "dryrun_warn"):
                card.set_state(card.state, count=card.state_count)
        self.status.setText("")
        self._set_caption(tr("dock.chat.side_caption", language))
        self._refresh_profile_ui()

    # -------------------------------------------------------- code card i18n
    def _card_translations(self):
        """Labels for the CodeCard, derived from the centralized catalog."""
        language = self._language
        return {
            "state.generating": tr("dock.chat.state.generating", language),
            "state.ready": tr("dock.chat.state.ready", language),
            "state.dryrun_ok": tr("dock.chat.state.dryrun_ok", language),
            "state.dryrun_warn": tr("dock.chat.state.dryrun_warn", language),
            "state.executing": tr("dock.chat.state.executing", language),
            "state.executed": tr("dock.chat.state.executed", language),
            "state.error": tr("dock.chat.state.error", language),
            "state.undone": tr("dock.chat.state.undone", language),
            "button.new_query": tr("dock.button.new_query", language),
            "button.retry": tr("dock.button.retry", language),
            "button.edit": tr("dock.button.edit", language),
            "button.edit_prompt": tr("dock.button.edit_prompt", language),
            "button.copy": tr("dock.button.copy", language),
            "button.dry_run": tr("dock.button.dry_run", language),
            "button.undo": tr("dock.button.undo", language),
            "button.console": tr("dock.console.toggle", language),
            "button.history": tr("dock.button.history", language),
            "button.export": tr("dock.button.export", language),
            "button.run": tr("dock.button.run_qgis", language),
            "badge.readonly": tr("dock.badge.readonly", language),
            "badge.editable": tr("dock.badge.editable", language),
            "editor.copy": tr("dock.editor.copy", language),
            "editor.select_all": tr("dock.editor.select_all", language),
            "editor.dry_run": tr("dock.editor.dry_run", language),
            "editor.run": tr("dock.editor.run", language),
            "tooltip.more": tr("dock.button.more_tooltip", language),
            "tooltip.undo": tr("dock.undo.tooltip", language),
            "tooltip.console": tr("dock.console.action_tooltip", language),
        }

    def _card_verification_text(self):
        """Verification badge for the current code card, in the active language."""
        report = getattr(self, "_code_report", None) or []
        errors, warnings = count_issues(report)
        if errors or warnings:
            return (
                tr("dock.chat.code_badge", self._language)
                + " · "
                + tr("dock.chat.warnings", self._language, count=errors + warnings)
            )
        return tr("dock.chat.code_badge", self._language) + " · ✔ " + tr("dock.chat.verified", self._language)

    def apply_icons(self, enabled):
        """Persist and apply the icon switch immediately, without a restart."""
        settings_module.get_settings().setValue("ui/icons", bool(enabled))
        settings_module.get_settings().sync()
        self._retranslate()
        self._refresh_history_panel()

    def _refresh_profile_ui(self):
        profile = get_profile(self.personality.active, self._language)
        self.profile_label.setText(tr("dock.profile.label", self._language, profile=profile["label"]))

    def _refresh_memory_ui(self):
        count = len(self.memory.turns)
        where = tr(
            "dock.memory.project" if self.memory.saved_in_project else "dock.memory.temp",
            self._language,
        )
        self.memory_label.setText(tr("dock.memory.label", self._language, count=count, where=where))
        # Memory is only shown in compact mode (top, next to AXO); wide mode
        # shows the profile at the top-left of the code panel instead.
        self.memory_label.setVisible(bool(self._compact))
        self.gear_save_action.setEnabled(count > 0)
        self.gear_memory_clear_action.setEnabled(count > 0)
        self._sync_history_turns()

    def save_memory_to_project(self):
        path = project_memory_path()
        if not path:
            QMessageBox.information(
                self,
                tr("dock.memory.save", self._language),
                tr("dock.memory.need_project", self._language),
            )
            return
        self.memory.refresh_storage(path)
        self.memory.save()
        self._refresh_memory_ui()
        self.status.setText(tr("dock.memory.saved", self._language))

    def clear_memory(self):
        if not self.memory.turns:
            return
        answer = QMessageBox.question(
            self,
            tr("dock.memory.clear_confirm.title", self._language),
            tr("dock.memory.clear_confirm.text", self._language, count=len(self.memory.turns)),
        )
        if answer != QMessageBox.Yes:
            return
        self.memory.clear()
        self._refresh_memory_ui()
        self.status.setText(tr("dock.memory.cleared", self._language))

    # ----------------------------------------------------- AXO idle cycle
    def _reset_idle(self):
        self._idle_index = 1

    def _tick_idle(self):
        if self._busy:
            return
        state = IDLE_CYCLE[self._idle_index % len(IDLE_CYCLE)]
        self._idle_index += 1
        if self.axo.state != state:
            self._set_axo_state(state, animate=False)

    def _react(self, state, animate=True):
        self._reset_idle()
        self._set_axo_state(state, animate)

    def _set_axo_state(self, state, animate=True):
        self.axo.set_state(state, animate=animate)

    # -------------------------------------------------------------- workflow
    def eventFilter(self, obj, event):
        if obj is self.prompt_edit and event.type() == QEvent.KeyPress:
            key = event.key()
            is_enter = key in (Qt.Key_Return, Qt.Key_Enter)
            if is_enter and not (event.modifiers() & Qt.ShiftModifier):
                self._send_or_stop()
                return True
        return super().eventFilter(obj, event)

    def _escape_pressed(self):
        if self._busy:
            self.stop_generation()

    def _send_or_stop(self):
        if self._busy:
            self.stop_generation()
        else:
            self.generate()

    def preload_preset(self, preset):
        """Fill the prompt with a preset chosen in the welcome dialog."""
        presets = get_presets(self._language)
        if preset in presets:
            self.prompt_edit.setPlainText(presets[preset])
            self.prompt_edit.setFocus()

    # ------------------------------------------------------------- generation
    def _set_generating(self, active):
        self.send_button.setEnabled(True)
        self.send_button.setText(tr("dock.button.stop" if active else "dock.button.send", self._language))
        self._sync_send_button_size()
        self.send_button.setObjectName("chatStopButton" if active else "chatSendButton")
        style = self.send_button.style()
        if style is not None:
            style.unpolish(self.send_button)
            style.polish(self.send_button)

    def _sync_send_button_size(self):
        """Fixed button size: same height as the text box and one stable width.

        The label switches between «Enviar» and «■ Detener»; the width is
        computed for the longest label so the input row never jumps.
        """
        labels = (
            tr("dock.button.send", self._language),
            tr("dock.button.stop", self._language),
        )
        metrics = self.send_button.fontMetrics()
        text_width = max(metrics.horizontalAdvance(label) for label in labels)
        self.send_button.setFixedSize(max(88, text_width + 30), INPUT_HEIGHT)

    def generate(self):
        instruction = self.prompt_edit.toPlainText().strip()
        if self._pending_clarifications:
            # The typed text is the answer to the current clarification.
            if not instruction:
                self.status.setText(tr("dock.clarify.status", self._language))
                self.prompt_edit.setFocus()
                return
            self.prompt_edit.clear()
            self._resolve_clarification(instruction)
            return
        if not instruction:
            self.status.setText(tr("dock.empty_prompt.text", self._language))
            self.prompt_edit.setFocus()
            return
        if self._busy:
            return
        if not self._pending_clarifications and is_small_talk(instruction):
            self._answer_small_talk(instruction)
            return
        self._reset_idle()
        self._pending_instruction = ""
        self._pending_answers = []
        self._pending_clarification = None
        self._last_instruction = instruction
        self._add_bubble(tr("dock.chat.you", self._language), instruction, "user")
        self.prompt_edit.clear()
        context_dict = collect_context(self.iface, instruction=instruction) if self.iface is not None else {}
        self._context = context_dict
        self._start_generation(instruction, context_dict)

    def _answer_small_talk(self, instruction):
        """Reply conversationally to greetings/thanks without asking for code."""
        self._reset_idle()
        self._last_instruction = instruction
        self._add_bubble(tr("dock.chat.you", self._language), instruction, "user")
        self.prompt_edit.clear()
        folded = instruction.lower()
        if any(word in folded for word in ("hola", "hi", "hello", "buenas", "hey", "qué tal", "que tal")):
            profile = get_profile(self.personality.active, self._language)
            reply = profile["greeting_welcome"]
        else:
            reply = tr("dock.chat.smalltalk.default", self._language)
        self._add_bubble(tr("dock.chat.axo", self._language), reply, "assistant")
        self.activity.stop()
        self._react("happy")
        self.status.setText("")
        self._set_caption(tr("dock.chat.side_caption", self._language))
        self._sync_history_turns()

    # ------------------------------------------------------ clarifications
    def _offer_clarifications(self, instruction, context_dict, clarifications, from_model=False):
        """Offer up to 3 sequential clarifying questions."""
        self._pending_instruction = instruction
        self._pending_answers = []
        self._clarify_from_model = bool(from_model)
        self._pending_clarifications = list(clarifications or [])
        if self._pending_clarifications:
            self._offer_clarification(self._pending_clarifications[0])

    def _offer_model_clarifications(self, questions):
        """The model decided to ask instead of guessing: show its questions."""
        self._offer_clarifications(
            self._last_instruction or "",
            self._context,
            questions,
            from_model=True,
        )

    def _offer_clarification(self, clarification):
        """Show a single clarification question with ALL options and a free box.

        Single-choice buttons answer immediately; multi-choice buttons toggle
        and the user confirms with the answer button (or types a custom value).
        """
        header = str(clarification.get("header") or "").strip()
        question = str(clarification.get("question") or "").strip()
        options = [str(option).strip() for option in (clarification.get("options") or []) if str(option).strip()]
        multiple = bool(clarification.get("multiple"))
        self._pending_clarification = {
            "header": header,
            "question": question,
            "options": options,
            "multiple": multiple,
        }
        label = f"{header} · {question}" if header else question
        self._add_bubble(tr("dock.chat.axo", self._language), label, "assistant")
        self.clarify_label.setText(label)
        self._rebuild_clarify_options(options, multiple)
        self.clarify_input.clear()
        self.clarify_box.show()
        self._update_clarify_hint()
        # Keep the running axolotls visible with the thinking text beside them
        # while AXO waits for the answer.
        profile = get_profile(self.personality.active, self._language)
        self.activity.start(
            tr("dock.activity.thinking", self._language),
            phrases=profile.get("thinking_messages") or [],
        )
        self._react("surprised")
        self.status.setText(tr("dock.clarify.status", self._language))
        self._set_caption(tr("dock.clarify.status", self._language))
        self.clarify_input.setFocus()

    def _update_clarify_hint(self):
        """Explain how to answer: one option, several, or free text."""
        hint = getattr(self, "clarify_hint", None)
        if hint is None:
            return
        clarification = getattr(self, "_pending_clarification", None)
        if not clarification:
            hint.hide()
            return
        if not clarification.get("options"):
            hint.setText(tr("dock.clarify.no_options", self._language))
        elif clarification.get("multiple"):
            hint.setText(tr("dock.clarify.multiple_hint", self._language))
        else:
            hint.setText(tr("dock.clarify.choose_or_type", self._language))
        hint.show()

    def _rebuild_clarify_options(self, options, multiple=False):
        """Create one button per suggested answer, showing ALL of them.

        Single-choice buttons answer immediately; multi-choice buttons toggle
        and the user confirms with the answer button (or types a custom value).
        """
        layout = self.clarify_options_layout
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._clarify_option_buttons = []
        options = [str(option) for option in (options or []) if str(option).strip()]
        if not options:
            self.clarify_options.hide()
            return
        self.clarify_options.show()
        longest = max(len(option) for option in options)
        columns = 1 if longest > 24 else 2

        # Single-choice: one button per option that answers immediately.
        if not multiple:
            for index, option in enumerate(options):
                button = QPushButton(option)
                button.setObjectName("chatClarifyOption")
                button.setCursor(Qt.PointingHandCursor)
                button.setToolTip(option)
                button.clicked.connect(lambda _=False, value=option: self._answer_clarification(value))
                self._clarify_option_buttons.append((button, option))
                layout.addWidget(button, index // columns, index % columns)
            return

        # Multi-choice: buttons are checkable; we show a summary button at the end.
        for index, option in enumerate(options):
            button = QPushButton(option)
            button.setObjectName("chatClarifyOption")
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(option)
            button.setCheckable(True)
            self._clarify_option_buttons.append((button, option))
            layout.addWidget(button, index // columns, index % columns)

        # Summary button that appears at the bottom of the options area.
        summary_row = QHBoxLayout()
        summary_row.addStretch(1)
        self.clarify_summary_button = QPushButton()
        self.clarify_summary_button.setObjectName("chatClarifySummary")
        self.clarify_summary_button.setCursor(Qt.PointingHandCursor)
        self.clarify_summary_button.setText(tr("dock.clarify.confirm_selection", self._language))
        self.clarify_summary_button.clicked.connect(self._confirm_selection)
        summary_row.addWidget(self.clarify_summary_button)
        layout.addLayout(summary_row, index // columns + 1, 0, 1, columns)

    def _selected_clarify_options(self):
        return [option for button, option in getattr(self, "_clarify_option_buttons", []) if button.isChecked()]

    def _confirm_selection(self):
        """Confirm the selected options and send them to the model."""
        selected = self._selected_clarify_options()
        if not selected:
            return
        answer = ", ".join(selected)
        self._answer_clarification(answer)

    def _answer_clarification(self, answer=None):
        """Answer the current question from an option button or the text box."""
        if not self._pending_clarifications:
            return
        typed = self.clarify_input.text().strip()
        if answer is None:
            selected = self._selected_clarify_options()
            parts = selected + ([typed] if typed and typed not in selected else [])
            answer = ", ".join(parts)
        else:
            typed = ""
        if not str(answer or "").strip():
            answer = self.prompt_edit.toPlainText().strip()
        if not str(answer or "").strip():
            self.status.setText(tr("dock.clarify.empty", self._language))
            self.clarify_input.setFocus()
            return
        self.clarify_input.clear()
        self.prompt_edit.clear()
        self._resolve_clarification(str(answer).strip())

    def _skip_clarifications(self):
        """Stop asking and generate with the original instruction as-is."""
        if not self._pending_clarifications:
            return
        combined = self._pending_instruction
        context = self._context
        self._clear_clarification()
        self.prompt_edit.clear()
        self.status.setText("")
        self._start_generation(combined, context)

    def _cancel_clarifications(self):
        """Drop the pending questions and return to a normal prompt."""
        if not self._pending_clarifications:
            return
        self._clear_clarification()
        self._pending_instruction = ""
        self._pending_answers = []
        self.prompt_edit.clear()
        self.clarify_input.clear()
        self.activity.stop()
        self.status.setText("")
        self._set_caption(tr("dock.chat.side_caption", self._language))
        self.prompt_edit.setFocus()

    def _clear_clarification(self):
        self._pending_clarification = None
        self._pending_clarifications = []
        self._clarify_option_buttons = []
        self._clarify_from_model = False
        self.clarify_box.hide()
        hint = getattr(self, "clarify_hint", None)
        if hint is not None:
            hint.hide()

    def _followup_instruction(self, answers):
        """Build the message the model receives with the user's answers."""
        joined = "\n".join(f"- {answer}" for answer in answers)
        if getattr(self, "_clarify_from_model", False):
            followup = tr("llm.clarify.followup", self._language, answers=joined)
            original = (self._pending_instruction or "").strip()
            return f"{original}\n\n{followup}" if original else followup
        ack = tr("dock.clarify.ack", self._language)
        return f"{self._pending_instruction}\n\n{ack}:\n{joined}"

    def _resolve_clarification(self, answer):
        """Store the answer, ask the next question or generate the code."""
        pending = self._pending_clarifications
        if not pending:
            return
        answer = str(answer or "").strip()
        if not answer:
            return
        current = pending[0]
        question = str(current.get("question") or "").strip()
        entry = f"{question} → {answer}" if question else answer
        self._pending_answers = list(getattr(self, "_pending_answers", [])) + [entry]
        self._pending_clarifications = pending[1:]
        self._add_bubble(tr("dock.chat.you", self._language), answer, "user")
        if self._pending_clarifications:
            self._offer_clarification(self._pending_clarifications[0])
            return
        combined = self._followup_instruction(self._pending_answers)
        context = self._context
        self._clarify_from_model = False
        self.clarify_box.hide()
        hint = getattr(self, "clarify_hint", None)
        if hint is not None:
            hint.hide()
        # Resend the original request plus the answers; the model now generates.
        self._start_generation(combined, context)

    def _start_generation(self, instruction, context_dict):
        self._reset_idle()
        self.memory.refresh_storage(project_memory_path())
        self._refresh_memory_ui()
        self._last_instruction = instruction
        self._context = context_dict
        context = format_context(context_dict) if context_dict else ""
        client = LLMClient(
            str(setting("api/key", "") or ""),
            str(setting("api/endpoint")),
            str(setting("api/model")),
            language=self._language,
        )
        self._client = client
        self._request_id += 1
        request_id = self._request_id
        self._busy = True
        self._set_generating(True)
        self._set_axo_state("thinking")
        self._set_caption(tr("dock.activity.thinking", self._language))
        self.status.setText("")
        profile = get_profile(self.personality.active, self._language)
        self.activity.start(
            tr("dock.activity.thinking", self._language),
            phrases=profile.get("thinking_messages") or [],
        )
        self._thread = GenerationThread(
            client.generate,
            instruction,
            context,
            self.personality.active,
            language=self._language,
            history=self.memory.history_for_model(),
            parent=None,
        )
        self._thread.succeeded.connect(lambda result, rid=request_id: self._generated(result, rid))
        self._thread.failed.connect(lambda message, rid=request_id: self._generation_failed(message, rid))
        self._thread.finished.connect(lambda rid=request_id: self._thread_finished(rid))
        self._thread.start()

    def closeEvent(self, event):
        if self._busy or self._thread is not None:
            self.stop_generation()
        for thread in list(self._stale_threads):
            try:
                if thread.isRunning():
                    thread.wait(1500)
            except RuntimeError:
                pass
        self._idle_timer.stop()
        self._thinking_timer.stop()
        super().closeEvent(event)

    def stop_generation(self):
        if not self._busy and self._thread is None:
            return
        self._request_id += 1
        client = self._client
        self._client = None
        if client is not None:
            try:
                client.cancel()
            except Exception:
                pass
        thread = self._thread
        self._thread = None
        if thread is not None:
            self._stale_threads.append(thread)
        self._busy = False
        self._set_generating(False)
        self._thinking_timer.stop()
        self.activity.stop()
        self._react("idle")
        self._set_caption(tr("dock.chat.side_caption", self._language))
        self.status.setText(tr("dock.chat.stopped", self._language))
        if not self.prompt_edit.toPlainText().strip() and self._last_instruction:
            self.prompt_edit.setPlainText(self._last_instruction)
        self._add_bubble(tr("dock.chat.axo", self._language), tr("dock.chat.stopped", self._language), "assistant")

    def _generated(self, result, request_id=None):
        if request_id is not None and request_id != self._request_id:
            return
        self._last_result = result
        if result.get("clarification"):
            # The model asked structured questions instead of guessing.
            questions = result.get("questions") or []
            self._react("surprised")
            self.activity.set_text(tr("dock.activity.thinking", self._language))
            self.status.setText(tr("dock.clarify.status", self._language))
            self._set_caption(tr("dock.clarify.status", self._language))
            self._offer_model_clarifications(questions)
            self._sync_history_turns()
            return
        if not result.get("code"):
            # Conversational answer from the model: never show a code card.
            reply = (result.get("explanation") or "").strip() or tr("dock.chat.smalltalk.default", self._language)
            instruction = self._last_instruction or ""
            # Heuristic clarification is only a fallback: if the model returned
            # plain text for a vague geo request, ask before generating.
            if instruction and not is_small_talk(instruction):
                clarifications = clarifications_for(instruction, self._context, self._language)
                if clarifications:
                    self._offer_clarifications(instruction, self._context, clarifications)
                    return
            self.activity.set_text(tr("dock.activity.generating", self._language))
            self._add_bubble(tr("dock.chat.axo", self._language), reply, "assistant")
            self._react("happy")
            self._set_caption(tr("dock.chat.side_caption", self._language))
            self.status.setText("")
            self.activity.finish(tr("dock.activity.done", self._language))
            self._sync_history_turns()
            return
        self.activity.set_text(tr("dock.activity.generating", self._language))
        explanation = (result.get("explanation") or "").strip() or tr("dock.chat.no_explanation", self._language)
        self._add_bubble(tr("dock.chat.axo", self._language), explanation, "assistant")
        previous = self._code_card
        if previous is not None:
            if self._code_row is not None:
                self.chat_layout.removeWidget(self._code_row)
                self._code_row.layout().removeWidget(previous)
                self._code_row.deleteLater()
                self._code_row = None
            previous.setParent(None)
            previous.deleteLater()
        card = CodeCard(
            tr("dock.chat.code_title", self._language),
            result["code"],
            tr("dock.button.edit", self._language),
            tr("dock.button.run_qgis", self._language),
            str(setting("ui/theme")),
        )
        self._code_report = result.get("report") or []
        card.set_translations(self._card_translations())
        card.badge.setText(self._card_verification_text())
        card.set_state("ready")
        card.executeRequested.connect(lambda c=card: self.confirm_and_execute(c))
        card.dryRunRequested.connect(lambda c=card: self.run_dry_run(c))
        card.dryRunSelectionRequested.connect(lambda text: self.run_dry_run(code=text))
        card.undoRequested.connect(self.undo_last_run)
        card.retryRequested.connect(self._retry_card)
        card.newQueryRequested.connect(self._card_new_query)
        card.editPromptRequested.connect(self._card_edit_prompt)
        card.consoleToggleRequested.connect(self._toggle_console)
        card.historyRequested.connect(self._toggle_history_panel)
        card.exportRequested.connect(self._export_code)
        card.copied.connect(self._on_copied)
        card.editToggled.connect(self._on_edit_toggled)
        self._code_card = card
        self._place_code_card(card)
        if self._code_report:
            self._add_bubble(
                tr("dock.chat.axo", self._language),
                self._format_issues(self._code_report),
                "assistant",
            )
        self.memory.add_turn(
            self._last_instruction,
            code=result.get("code", ""),
            explanation=result.get("explanation", ""),
            created_layers=[],
            ok=True,
        )
        self._refresh_memory_ui()
        self._react("success")
        self._set_caption(tr("dock.chat.side_ready", self._language))
        profile = get_profile(self.personality.active, self._language)
        self.status.setText(random.choice(profile["success_messages"]))
        self.activity.finish(tr("dock.activity.done", self._language))

    def _generation_failed(self, message, request_id=None):
        if request_id is not None and request_id != self._request_id:
            return
        self._busy = False
        self._react("angry")
        self._set_caption(tr("dock.chat.side_error", self._language))
        if not self.prompt_edit.toPlainText().strip() and self._last_instruction:
            self.prompt_edit.setPlainText(self._last_instruction)
        profile = get_profile(self.personality.active, self._language)
        self.status.setText(profile["error_messages"][0] + " " + message)
        self._add_bubble(
            tr("dock.chat.axo", self._language),
            tr("dock.chat.error", self._language) + "\n" + message,
            "assistant",
        )
        self.memory.add_turn(self._last_instruction, ok=False, error=message)
        self._refresh_memory_ui()
        self.activity.stop()

    def _thread_finished(self, request_id=None):
        alive = []
        for thread in self._stale_threads:
            try:
                if thread.isRunning():
                    alive.append(thread)
            except RuntimeError:
                pass
        self._stale_threads = alive
        if request_id is not None and request_id != self._request_id:
            return
        self._thinking_timer.stop()
        self._busy = False
        self._set_generating(False)
        self._client = None
        self._thread = None

    def _rotate_thinking(self):
        profile = get_profile(self.personality.active, self._language)
        self.status.setText(capitalize_first(random.choice(profile["thinking_messages"])))

    # -------------------------------------------------------------- actions
    def _on_copied(self):
        self._react("happy")
        self.status.setText(tr("dock.copy.done", self._language))

    def _on_edit_toggled(self, editable):
        if editable:
            self._react("surprised")

    def confirm_and_execute(self, card=None):
        card = card or self._code_card
        if card is None:
            return
        self._reset_idle()
        code = card.code()
        answer = QMessageBox.warning(
            self,
            tr("dock.confirm.title", self._language),
            tr("dock.confirm.text", self._language),
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        if answer != QMessageBox.Yes:
            return
        card.mark_executing(tr("dock.chat.state.executing", self._language))
        self._set_axo_state("thinking")
        self._set_caption(tr("dock.activity.executing", self._language))
        profile = get_profile(self.personality.active, self._language)
        self.activity.start(
            tr("dock.activity.executing", self._language),
            phrases=profile.get("thinking_messages") or [],
        )
        self._show_console()
        self._append_console(tr("dock.console.start", self._language))
        QApplication.processEvents()
        try:
            namespace = execute_code(code, self.iface, confirmed=True)
            self._last_created_layers = created_layer_ids(namespace)
            self._last_error_for_retry = ""
            self._append_execution_output(namespace)
            self._append_console(tr("dock.console.done", self._language, count=len(self._last_created_layers)))
        except Exception as exc:
            self._busy = False
            self._react("sad")
            self._set_caption(tr("dock.chat.side_error", self._language))
            profile = get_profile(self.personality.active, self._language)
            self.status.setText(profile["error_messages"][0])
            self.activity.stop()
            card.set_running(False)
            partial = getattr(exc, "geoai_namespace", None)
            if partial:
                self._last_created_layers = created_layer_ids(partial)
            hint = getattr(exc, "geoai_hint", "") or runtime_hint(exc, code)
            hint_line = tr("error.runtime.hint", self._language, hint=hint) if hint else ""
            version = qgis_version()
            tb = traceback.format_exc()
            retry_block = [tb.strip()]
            if hint_line:
                retry_block.append(hint_line)
            if version:
                retry_block.append(f"QGIS {version}")
            self._last_error_for_retry = "\n".join(retry_block)[:1600]
            card.set_state("error")
            card.set_undo_available(len(self._last_created_layers))
            self._append_execution_output(partial or {"_geoai_traceback": tb})
            self._append_console(tr("dock.console.failed", self._language, error=str(exc)))
            if hint_line:
                self._append_console(hint_line)
            if version:
                self._append_console(f"> QGIS {version}")
            QApplication.processEvents()
            self.memory.record_execution(False, error=str(exc), created_layers=self._last_created_layers)
            self._refresh_memory_ui()
            details = QMessageBox(self)
            details.setIcon(QMessageBox.Warning)
            details.setWindowTitle(tr("dock.execute_error.title", self._language))
            details.setText(tr("dock.execute_error.text", self._language, error=str(exc)))
            informative = tr("dock.execute_error.advice", self._language)
            if hint_line:
                informative += "\n\n" + hint_line
            if version:
                informative += f"\nQGIS {version}"
            details.setInformativeText(informative)
            details.setDetailedText(tb)
            retry_button = details.addButton(tr("dock.retry.button", self._language), QMessageBox.ActionRole)
            details.addButton(QMessageBox.Ok)
            details.exec_()
            if details.clickedButton() is retry_button:
                self._retry_with_error(str(exc))
        else:
            self._react("happy")
            self._set_caption(tr("dock.chat.side_ready", self._language))
            profile = get_profile(self.personality.active, self._language)
            self.status.setText(random.choice(profile["success_messages"]))
            self._add_history(tr("dock.history.executed", self._language))
            count = len(self._last_created_layers)
            self._add_bubble(
                tr("dock.chat.axo", self._language),
                tr("dock.chat.executed", self._language),
                "assistant",
            )
            card.mark_executed(
                tr("dock.chat.state.executed", self._language, count=count),
                count=count,
            )
            card.set_undo_available(count)
            self.activity.finish(tr("dock.activity.done", self._language))
            self.memory.record_execution(True, created_layers=self._last_created_layers)
            self._refresh_memory_ui()

    def _retry_with_error(self, error):
        detail = (str(error) or "error desconocido").strip()[:600]
        version = qgis_version() or "3.x"
        if self._last_error_for_retry:
            detail = self._last_error_for_retry
        self.prompt_edit.setPlainText(tr("dock.retry.instruction", self._language, error=detail, version=version))
        self.prompt_edit.setFocus()
        self.generate()

    def _retry_card(self):
        """Primary button in the error state: retry with the real error."""
        detail = self._last_error_for_retry or tr("dock.execute_error.title", self._language)
        self._retry_with_error(detail)

    def _card_new_query(self):
        """Primary button after execution: start a clean prompt."""
        self.prompt_edit.clear()
        self.status.setText("")
        self._set_caption(tr("dock.chat.side_caption", self._language))
        self.prompt_edit.setFocus()

    def _card_edit_prompt(self):
        """Reuse the last prompt as a starting point for a new query."""
        if self._last_instruction:
            self.prompt_edit.setPlainText(self._last_instruction)
        self.prompt_edit.setFocus()

    def _export_code(self):
        """Save the generated code of the current card to a .py file."""
        card = self._code_card
        if card is None:
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("dock.chat.export.title", self._language, icons=False),
            "axolote_script.py",
            tr("dock.chat.export.filter", self._language, icons=False),
        )
        if not path:
            return
        if not path.lower().endswith(".py"):
            path += ".py"
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(card.code())
        except OSError as exc:
            QMessageBox.warning(
                self,
                tr("dock.chat.export.title", self._language, icons=False),
                tr("dock.chat.export.failed", self._language, error=str(exc)),
            )
            return
        self.status.setText(tr("dock.chat.export.done", self._language, path=path))

    def run_dry_run(self, card=None, code=None):
        card = card or self._code_card
        target_code = code if code is not None else (card.code() if card is not None else "")
        if card is None and code is None:
            return
        self._reset_idle()
        try:
            report = dry_run(target_code)
        except Exception as exc:
            self._react("sad")
            if code is None and card is not None:
                card.set_state("dryrun_warn", count=1)
            QMessageBox.warning(
                self,
                tr("dock.dryrun.title", self._language),
                tr("dock.dryrun.failed", self._language, message=str(exc)),
            )
            return
        issues = report.get("issues") or []
        if issues:
            self._react("sad")
            if code is None and card is not None:
                card.set_state("dryrun_warn", count=len(issues))
            QMessageBox.warning(
                self,
                tr("dock.dryrun.title", self._language),
                self._format_issues(issues),
            )
            return
        self._react("surprised")
        if code is None and card is not None:
            card.set_state("dryrun_ok", count=0)
        QMessageBox.information(
            self,
            tr("dock.dryrun.title", self._language),
            tr(
                "dock.dryrun.ok",
                self._language,
                lines=report["lines"],
                statements=report["statements"],
            ),
        )

    def _format_issues(self, issues):
        lines = [tr("dock.dryrun.issues", self._language)]
        for issue in issues[:8]:
            line = f"- L{issue['line']}: {issue['message']}"
            if issue.get("suggestion"):
                line += f" → {issue['suggestion']}"
            lines.append(line)
        return "\n".join(lines)

    def undo_last_run(self):
        self._reset_idle()
        if not self._last_created_layers:
            QMessageBox.information(
                self,
                tr("dock.undo.title", self._language),
                tr("dock.undo.none", self._language),
            )
            return
        removed = undo_layers(self._last_created_layers)
        self._last_created_layers = []
        if self._code_card is not None:
            self._code_card.set_undo_available(0)
            if self._code_card.state in ("executed", "error"):
                self._code_card.set_state("undone")
        self._react("happy")
        QMessageBox.information(
            self,
            tr("dock.undo.title", self._language),
            tr("dock.undo.done", self._language, count=removed),
        )

    # ------------------------------------------------------------- history
    def _add_history(self, action):
        item = datetime.now().strftime("%Y-%m-%d %H:%M:%S") + " · " + action
        self._history.append(item)

    # -------------------------------------------------------------- actions
    def open_settings(self):
        dialog = SettingsDialog(self)
        dialog.themeChanged.connect(self.apply_current_theme)
        dialog.personalityChanged.connect(self.personality.set_personality)
        dialog.languageChanged.connect(self.apply_language)
        dialog.iconsChanged.connect(self.apply_icons)
        dialog.exec_()

    def show_welcome(self):
        dialog = WelcomeDialog(self.personality.active, self, language=self._language)
        dialog.presetChosen.connect(self.preload_preset)
        dialog.settingsRequested.connect(self.open_settings)
        dialog.exec_()

    def apply_current_theme(self, theme_name):
        apply_theme(self.widget(), theme_name)
        self.highlighter_theme = theme_name
        if self._code_card is not None:
            self._code_card.set_theme(theme_name)

    def _personality_changed(self, personality):
        profile = get_profile(personality, self._language)
        self.axo.set_personality(profile)
        self._refresh_profile_ui()
        self._set_caption(tr("dock.chat.side_caption", self._language))
