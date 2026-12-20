from unittest.mock import Mock

from qgis.PyQt import QtWidgets
from qgis.PyQt.QtWidgets import QApplication

import geoai_assistant.chat_history as chat_history_module
import geoai_assistant.dock_widget as dock_module
import geoai_assistant.memory as memory_module
from geoai_assistant.dock_widget import IDLE_CYCLE, GeoAIDockWidget


def make_dock(monkeypatch, tmp_path):
    monkeypatch.setattr(dock_module, "collect_context", lambda iface, instruction="": {})
    monkeypatch.setattr(dock_module, "project_memory_path", lambda: None)
    monkeypatch.setattr(memory_module, "temp_memory_path", lambda: tmp_path / "sesion-test-dock.json")
    monkeypatch.setattr(chat_history_module, "history_path", lambda: tmp_path / "historial" / "chats.json")
    return GeoAIDockWidget(iface=Mock())


def test_dock_initializes_with_default_values(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    assert dock._language == "es"
    assert dock._busy is False
    assert dock._last_instruction == ""
    assert dock._context == {}
    assert dock._pending_clarifications == []
    assert dock._pending_clarification is None
    assert dock._clarify_option_buttons == []
    assert dock._code_report == []
    assert dock._last_error_for_retry == ""
    assert dock.memory is not None


def test_dock_has_correct_idle_cycle(qapp, monkeypatch, fake_settings, tmp_path):
    make_dock(monkeypatch, tmp_path)
    assert IDLE_CYCLE == ("idle", "happy", "sleepy", "surprised", "welcome")


def test_dock_has_activity_bar(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    assert dock.activity is not None
    assert dock.activity.running is False
    assert not dock.activity.isVisible()


def test_dock_has_console(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    assert dock.console is not None
    assert dock.console_box is not None
    assert dock.console_box.isHidden()


def test_dock_has_no_context_card(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    # Context card removed; context is only sent to the model
    assert not hasattr(dock, "context_card")


def test_dock_has_code_card(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    assert dock._code_card is None
    assert dock._code_row is None
    assert dock.code_host is not None


def test_dock_has_gear_menu(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    assert dock.gear_button is not None
    assert dock.gear_menu is not None
    assert dock.gear_save_action is not None
    assert dock.gear_memory_clear_action is not None
    assert dock.gear_console_action is not None
    assert dock.gear_settings_action is not None


def test_dock_memory_row_has_no_buttons(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    assert dock.memory_label is not None
    assert dock.profile_label is not None
    # Save/clear memory moved to the gear menu
    assert not hasattr(dock, "memory_clear_button")


def test_dock_has_gear_actions(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    # Console toggle lives in the gear menu
    assert dock.gear_console_action is not None


def test_dock_has_console_buttons(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    assert dock.console_clear_button is not None
    assert dock.console_copy_button is not None
    # Clear/copy buttons are always visible inside the console panel
    assert not dock.console_clear_button.isHidden()
    assert not dock.console_copy_button.isHidden()


def test_dock_has_clarify_box(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    assert dock.clarify_box is not None
    assert dock.clarify_label is not None


def test_dock_has_no_preset_combo_or_quick_buttons(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    assert not hasattr(dock, "preset_combo")
    assert not hasattr(dock, "quick_buttons")
    assert not hasattr(dock, "quick_layout")
    assert not hasattr(dock, "quick_scroll")


def test_clear_console(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    dock.console.appendPlainText("test")
    assert dock.console.toPlainText() == "test"
    dock._clear_console()
    assert dock.console.toPlainText() == ""
    dock.close()


def test_copy_console(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    dock.console.setPlainText("test")
    dock._copy_console()
    assert QApplication.clipboard().text() == "test"
    dock.close()


def test_clear_memory(qapp, monkeypatch, fake_settings, tmp_path):
    # Auto-confirm the QMessageBox question so the test does not block
    from unittest.mock import Mock

    monkeypatch.setattr(QtWidgets.QMessageBox, "question", staticmethod(Mock(return_value=QtWidgets.QMessageBox.Yes)))
    dock = make_dock(monkeypatch, tmp_path)
    dock.memory.add_turn("test", ok=True)
    assert len(dock.memory.turns) > 0
    dock.clear_memory()
    assert len(dock.memory.turns) == 0
    dock.close()


def test_clarification_answer_resolves_once(qapp, monkeypatch, fake_settings, tmp_path):
    """Answering a clarification must advance, never re-ask the same question."""
    calls = []
    dock = make_dock(monkeypatch, tmp_path)
    monkeypatch.setattr(dock, "_start_generation", lambda instruction, ctx: calls.append(instruction))
    dock._pending_instruction = "haz estadísticas"
    dock._pending_answers = []
    dock._pending_clarifications = [
        {"question": "¿Qué campo?"},
        {"question": "¿Qué CRS?"},
    ]
    dock._resolve_clarification("valor")
    assert dock._pending_clarifications == [{"question": "¿Qué CRS?"}]
    assert calls == []
    dock._resolve_clarification("4326")
    assert dock._pending_clarifications == []
    assert calls and "valor" in calls[0] and "4326" in calls[0]
    dock.close()


def test_generate_with_pending_clarification_uses_typed_text(qapp, monkeypatch, fake_settings, tmp_path):
    """Typing an answer while a clarification is pending resolves it."""
    calls = []
    dock = make_dock(monkeypatch, tmp_path)
    monkeypatch.setattr(dock, "_start_generation", lambda instruction, ctx: calls.append(instruction))
    dock._pending_instruction = "haz estadísticas"
    dock._pending_answers = []
    dock._pending_clarifications = [{"question": "¿Qué campo?"}]
    dock.prompt_edit.setPlainText("valor")
    dock.generate()
    assert dock._pending_clarifications == []
    assert calls and "valor" in calls[0]
    assert dock.prompt_edit.toPlainText() == ""
    dock.close()


def test_header_has_history_button_not_language_combo(qapp, monkeypatch, fake_settings, tmp_path):
    """Language lives in Settings; the header now has the history button."""
    dock = make_dock(monkeypatch, tmp_path)
    assert not hasattr(dock, "language_combo")
    assert dock.history_button.text() == "💬"
    assert dock.gear_button.text() == "⚙"
    # The gear moved into the history drawer, pinned at the bottom.
    assert dock.header.indexOf(dock.gear_button) == -1
    assert dock.history_panel.isAncestorOf(dock.gear_button)
    assert dock.history_panel.isHidden()
    assert dock.header_divider is not None
    dock.close()


def test_history_item_has_labels_and_reachable_menu(qapp, monkeypatch, fake_settings, tmp_path):
    """Each history row shows elided title/preview text and a visible ⋮ menu."""
    dock = make_dock(monkeypatch, tmp_path)
    dock._add_bubble("Tú", "hola, crea un buffer muy largo para probar el recorte", "user")
    dock._refresh_history_panel()
    items = dock.history_list_container.findChildren(QtWidgets.QFrame, "chatHistoryItem")
    assert len(items) == 1
    item = items[0]
    titles = item.findChildren(QtWidgets.QLabel, "chatHistoryItemTitle")
    previews = item.findChildren(QtWidgets.QLabel, "chatHistoryItemPreview")
    more = item.findChild(QtWidgets.QToolButton, "chatHistoryMore")
    assert titles and titles[0].full_text().startswith("hola")
    assert previews and previews[0].full_text()
    assert more is not None and more.menu() is not None
    assert more.menu().actions()[-1].text().endswith("Eliminar")
    dock.close()


def test_delete_non_current_chat_keeps_other(qapp, monkeypatch, fake_settings, tmp_path):
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", staticmethod(Mock(return_value=QtWidgets.QMessageBox.Yes)))
    dock = make_dock(monkeypatch, tmp_path)
    dock._add_bubble("Tú", "primer chat", "user")
    first_id = dock._current_chat_id
    dock.new_chat()
    dock._add_bubble("Tú", "segundo chat", "user")
    second_id = dock._current_chat_id
    assert first_id != second_id
    dock._delete_chat(first_id, "primer chat")
    assert dock.chat_history.get(first_id) is None
    assert dock.chat_history.get(second_id) is not None
    assert dock._current_chat_id == second_id
    dock.close()


def test_activity_text_is_not_duplicated_in_status(qapp, monkeypatch, fake_settings, tmp_path):
    """The thinking phrase lives only next to the axolotls, not repeated below."""
    dock = make_dock(monkeypatch, tmp_path)
    dock.status.setText("")
    dock.activity.start("AXO está pensando…", phrases=["Resolviendo geometrías…"])
    dock.activity._show_next_phrase()
    assert dock.status.text() == ""
    dock.activity.stop()
    dock.close()


def test_send_button_keeps_one_fixed_size_like_the_text_box(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    dock._set_generating(False)
    idle_size = dock.send_button.size()
    assert dock.send_button.height() == dock.prompt_edit.height()
    dock._set_generating(True)
    assert dock.send_button.size() == idle_size
    assert dock.send_button.text().endswith("Detener")
    dock.close()


def test_clarification_card_shows_options_and_answers(qapp, monkeypatch, fake_settings, tmp_path):
    """The clarify card lists clickable options, keeps axolotls running and answers."""
    dock = make_dock(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(dock, "_start_generation", lambda instruction, ctx: calls.append(instruction))
    dock._pending_instruction = "haz buffer"
    dock._pending_answers = []
    dock._pending_clarifications = [
        {"question": "¿Qué distancia?", "options": ["100 m", "500 m"]},
    ]
    dock._offer_clarification(dock._pending_clarifications[0])
    assert not dock.clarify_box.isHidden()
    assert not dock.activity.isHidden()
    assert dock.activity.phrases
    buttons = dock.clarify_options.findChildren(QtWidgets.QPushButton)
    assert [button.text() for button in buttons] == ["100 m", "500 m"]
    buttons[1].click()
    assert calls and "500 m" in calls[0]
    assert dock.clarify_box.isHidden()
    dock.close()


def test_clarification_free_text_answer(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(dock, "_start_generation", lambda instruction, ctx: calls.append(instruction))
    dock._pending_instruction = "haz buffer"
    dock._pending_answers = []
    dock._pending_clarifications = [{"question": "¿Qué distancia?", "options": ["100 m"]}]
    dock._offer_clarification(dock._pending_clarifications[0])
    dock._answer_clarification()  # empty: stays waiting with a hint
    assert dock._pending_clarifications
    assert dock.status.text() == "Escribe o elige una respuesta."
    dock.clarify_input.setText("750 m")
    dock._answer_clarification()
    assert calls and "750 m" in calls[0]
    dock.close()


def test_clarification_can_be_skipped_or_cancelled(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(dock, "_start_generation", lambda instruction, ctx: calls.append(instruction))
    dock._pending_instruction = "haz buffer"
    dock._pending_answers = ["500 m"]
    dock._pending_clarifications = [{"question": "¿Qué campo?"}]
    dock._offer_clarification(dock._pending_clarifications[0])
    dock._skip_clarifications()
    # «Generar igual» reuses the original instruction and stops asking.
    assert calls and "haz buffer" in calls[0]
    assert dock.clarify_box.isHidden()

    calls.clear()
    dock._pending_instruction = "haz buffer"
    dock._pending_answers = []
    dock._pending_clarifications = [{"question": "¿Qué campo?"}]
    dock._offer_clarification(dock._pending_clarifications[0])
    dock._cancel_clarifications()
    assert calls == []
    assert dock._pending_clarifications == []
    assert dock.clarify_box.isHidden()
    assert dock.activity.isHidden()
    dock.close()


def test_gear_menu_actions_are_connected(qapp, monkeypatch, fake_settings, tmp_path):
    """The gear menu keeps its actions (memory, console, settings) working."""
    dock = make_dock(monkeypatch, tmp_path)
    actions = dock.gear_menu.actions()
    labels = [action.text() for action in actions if not action.isSeparator()]
    assert labels[0].endswith("Guardar en proyecto")
    assert any(label.endswith("Borrar") for label in labels)
    assert dock.gear_console_action.text() == "Consola"
    assert dock.gear_settings_action.text().endswith("Ajustes…")
    # Trigger the console action and verify it actually toggles the panel.
    before = dock.console_box.isHidden()
    dock.gear_console_action.trigger()
    assert dock.console_box.isHidden() != before
    dock.close()


def test_settings_action_is_translated(qapp, monkeypatch, fake_settings, tmp_path):
    """The gear menu shows a real translation, not the raw key."""
    dock = make_dock(monkeypatch, tmp_path)
    assert dock.gear_settings_action.text().endswith("Ajustes…")
    dock.close()


def test_dock_has_resizable_splitter(qapp, monkeypatch, fake_settings, tmp_path):
    """History drawer + chat + code panel live in a splitter."""
    dock = make_dock(monkeypatch, tmp_path)
    assert isinstance(dock.splitter, QtWidgets.QSplitter)
    assert dock.splitter.count() == 3
    assert not dock.splitter.childrenCollapsible()
    dock.close()


def test_splitter_is_laid_out_in_root(qapp, monkeypatch, fake_settings, tmp_path):
    """The splitter must be inside a layout of the dock root, otherwise the
    content collapses into the top-left corner."""
    dock = make_dock(monkeypatch, tmp_path)
    root = dock.widget()
    layout = root.layout()
    assert layout is not None
    assert dock.splitter.parent() is root
    assert layout.indexOf(dock.splitter) >= 0
    dock.resize(780, 640)
    dock.show()
    qapp.processEvents()
    assert dock.splitter.width() > 400
    assert dock.splitter.height() > 300
    qapp.processEvents()
    hist_w, main_w, side_w = dock.splitter.sizes()
    assert hist_w == 0
    assert main_w > side_w > 0
    dock.close()


def test_history_drawer_saves_and_reopens_chats(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    dock._set_history_panel_visible(True)
    assert not dock.history_panel.isHidden()
    dock._set_history_panel_visible(False)
    assert dock.history_panel.isHidden()

    dock._add_bubble("Tú", "crea un buffer", "user")
    dock._add_bubble("AXO", "Aquí tienes el código", "assistant")
    first_id = dock._current_chat_id
    assert first_id in [chat["id"] for chat in dock.chat_history.chats]
    chat = dock.chat_history.get(first_id)
    assert chat["titulo"] == "crea un buffer"
    assert len(chat["mensajes"]) == 2

    dock.new_chat()
    assert dock._current_chat_id != first_id
    assert len(dock.chat_history.chats) >= 2

    dock.open_chat(first_id)
    assert dock._current_chat_id == first_id
    texts = []
    for i in range(dock.chat_layout.count()):
        widget = dock.chat_layout.itemAt(i).widget()
        if widget is not None:
            for label in widget.findChildren(QtWidgets.QLabel):
                texts.append(label.text())
    assert "crea un buffer" in texts
    assert "Aquí tienes el código" in texts
    dock.close()


def test_history_delete_chat(qapp, monkeypatch, fake_settings, tmp_path):
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", staticmethod(Mock(return_value=QtWidgets.QMessageBox.Yes)))
    dock = make_dock(monkeypatch, tmp_path)
    dock._add_bubble("Tú", "hola", "user")
    chat_id = dock._current_chat_id
    dock._delete_chat(chat_id, "hola")
    assert dock.chat_history.get(chat_id) is None
    assert dock._current_chat_id is not None
    assert dock._current_chat_id != chat_id
    dock.close()


def test_small_talk_answers_without_code_or_model(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(dock, "_start_generation", lambda instruction, ctx: calls.append(instruction))
    dock.prompt_edit.setPlainText("Hola cómo estás")
    dock.generate()
    assert calls == []
    assert dock._code_card is None
    assert dock.prompt_edit.toPlainText() == ""
    chat = dock.chat_history.get(dock._current_chat_id)
    assert len(chat["mensajes"]) == 2
    assert "hola" in chat["mensajes"][0]["text"].lower()
    dock.close()


def test_profile_and_memory_positions_by_mode(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    dock._apply_layout_mode(True)
    assert dock.info_layout.indexOf(dock.profile_label) >= 0
    assert not dock.memory_label.isHidden()
    dock._apply_layout_mode(False)
    assert dock.side_layout.indexOf(dock.profile_label) >= 0
    assert dock.memory_label.isHidden()
    assert "Perfil:" in dock.profile_label.text()
    dock.close()


def test_model_clarifications_show_all_options_and_resend_answers(qapp, monkeypatch, fake_settings, tmp_path):
    """The model asks first: every option is shown and answers are resent."""
    dock = make_dock(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(dock, "_start_generation", lambda instruction, ctx: calls.append(instruction))
    dock._last_instruction = "haz un buffer"
    options = [f"capa_{index}" for index in range(8)]
    dock._generated(
        {
            "clarification": True,
            "questions": [{"header": "Capa", "question": "¿Sobre qué capa?", "options": options, "multiple": False}],
        }
    )
    assert not dock.clarify_box.isHidden()
    buttons = dock.clarify_options.findChildren(QtWidgets.QPushButton)
    assert len(buttons) == 8
    buttons[6].click()
    assert calls and "haz un buffer" in calls[0]
    assert "capa_6" in calls[0]
    assert "¿Sobre qué capa?" in calls[0]
    dock.close()


def test_multiple_choice_clarification_combines_selection_and_custom_text(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(dock, "_start_generation", lambda instruction, ctx: calls.append(instruction))
    dock._pending_instruction = "estadísticas"
    dock._pending_answers = []
    dock._pending_clarifications = [{"question": "¿Qué campos?", "options": ["a", "b", "c"], "multiple": True}]
    dock._offer_clarification(dock._pending_clarifications[0])
    buttons = dock.clarify_options.findChildren(QtWidgets.QPushButton)
    buttons[0].setChecked(True)
    buttons[2].setChecked(True)
    dock.clarify_input.setText("otro_campo")
    dock._answer_clarification()
    assert calls and "a, c, otro_campo" in calls[0]
    assert "¿Qué campos? → a, c, otro_campo" in calls[0]
    dock.close()


def test_icons_toggle_updates_labels_live(qapp, monkeypatch, fake_settings, tmp_path):
    fake_settings["ui/icons"] = True
    dock = make_dock(monkeypatch, tmp_path)
    assert dock.send_button.text() == "🚀 Enviar"
    dock.apply_icons(False)
    assert dock.send_button.text() == "Enviar"
    assert fake_settings["ui/icons"] is False
    dock.apply_icons(True)
    assert dock.send_button.text() == "🚀 Enviar"
    dock.close()


def test_retry_instruction_includes_qgis_version_and_real_error(qapp, monkeypatch, fake_settings, tmp_path):
    dock = make_dock(monkeypatch, tmp_path)
    monkeypatch.setattr(dock_module, "qgis_version", lambda: "3.40.5")
    captured = {}
    monkeypatch.setattr(dock, "generate", lambda: captured.setdefault("text", dock.prompt_edit.toPlainText()))
    dock._last_error_for_retry = "Traceback ... NameError: name 'QgsGeometry' is not defined"
    dock._retry_with_error("NameError")
    assert "3.40.5" in captured["text"]
    assert "QgsGeometry" in captured["text"]
    dock.close()
