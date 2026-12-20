from qgis.PyQt.QtWidgets import QApplication

from geoai_assistant.chat_widgets import ChatBubble, CodeCard, ContextCard


def test_chat_bubble_roles_and_text(qapp):
    user = ChatBubble("Tú", "Haz un buffer", "user")
    assistant = ChatBubble("AXO", "Va, aquí está", "assistant")
    assert user.objectName() == "chatBubbleUser"
    assert assistant.objectName() == "chatBubbleAssistant"
    assert user.body.text() == "Haz un buffer"
    user.set_text("otra cosa")
    assert user.body.text() == "otra cosa"


def test_context_card_toggles_visibility(qapp):
    card = ContextCard("> Contexto", "Ver contexto", "3 capas")
    assert card.text.isHidden()
    card.toggle.setChecked(True)
    assert not card.text.isHidden()
    card.toggle.setChecked(False)
    assert card.text.isHidden()


def test_code_card_edit_run_and_executed(qapp):
    card = CodeCard("Código", "print(1)", "Editar", "Ejecutar", "axo")
    assert card.code() == "print(1)"
    assert not card.code_edit.isReadOnly()
    card.edit_button.setChecked(False)
    assert card.code_edit.isReadOnly()
    card.edit_button.setChecked(True)
    assert not card.code_edit.isReadOnly()

    emitted = []
    card.executeRequested.connect(lambda: emitted.append(True))
    card.run_button.click()
    assert emitted == [True]

    card.set_running(True)
    assert not card.run_button.isEnabled()
    card.mark_executed("✔ Ejecutado", count=2)
    assert card.state == "executed"
    assert card.state_badge.text() == "✔ Ejecutado"
    # The contextual primary button becomes "Nueva consulta" and stays enabled.
    assert card.run_button.text().endswith("Nueva consulta")
    assert card.run_button.isEnabled()
    assert card.code_edit.isReadOnly()


def test_code_card_run_reenabled_after_edit(qapp):
    card = CodeCard("C", "print(1)", "Editar", "Ejecutar", "axo")
    card.mark_executed("✔ Ejecutado")
    assert card.state == "executed"
    assert card.run_button.isEnabled()
    assert card.code_edit.isReadOnly()
    card.edit_button.setChecked(True)
    assert card.run_button.isEnabled()
    assert card.run_button.text() == "Ejecutar"
    assert not card.code_edit.isReadOnly()

    card.mark_executed("✔ Ejecutado")
    card.code_edit.setPlainText("print(2)")
    assert card.run_button.isEnabled()


def test_code_card_line_numbers_and_new_actions(qapp):
    card = CodeCard("Código", "print(1)\nprint(2)", "Editar", "Ejecutar en QGIS", "axo")
    card.set_labels(copy_label="Copiar", dry_run_label="Simular", undo_label="Deshacer", badge="Solo lectura")
    assert card.badge.text() == "Solo lectura"
    assert card.copy_button.text() == "Copiar"
    assert card.dry_run_button.text() == "Simular"
    assert card.undo_button.text() == "Deshacer"
    assert card.code_edit.line_number_area_width() > 0

    events = []
    card.dryRunRequested.connect(lambda: events.append("dry"))
    card.undoRequested.connect(lambda: events.append("undo"))
    card.dry_run_button.click()
    card.undo_button.click()
    assert events == ["dry", "undo"]

    card.copy_code()
    assert QApplication.clipboard().text() == "print(1)\nprint(2)"


def test_code_card_emits_copied_and_edit_toggled(qapp):
    card = CodeCard("Código", "print(1)", "Editar", "Ejecutar", "axo")
    events = []
    card.copied.connect(lambda: events.append("copied"))
    card.editToggled.connect(lambda editable: events.append(("edit", editable)))
    card.copy_code()
    assert events[0] == "copied"
    card.edit_button.setChecked(False)
    card.edit_button.setChecked(True)
    assert events[1:] == [("edit", False), ("edit", True)]


def test_code_card_groups_secondary_actions_in_dropdown(qapp):
    card = CodeCard("Código", "print(1)", "Editar", "Ejecutar", "axo")
    # Legacy buttons remain for compatibility but are not shown.
    for button in (card.edit_button, card.copy_button, card.dry_run_button, card.undo_button):
        assert button.isHidden()
    assert card.actions_button.menu() is card.actions_menu
    assert card.actions_button.text() == "⋯"

    card.set_labels(
        copy_label="Copiar",
        dry_run_label="Simular",
        undo_label="Deshacer",
        edit_label="Editar de nuevo",
    )
    assert card.edit_action.text() == "Editar de nuevo"
    assert card.copy_action.text() == "Copiar"
    assert card.dry_run_action.text().split("\t")[0] == "Simular"
    assert card.undo_action.text() == "Deshacer"

    events = []
    card.dryRunRequested.connect(lambda: events.append("dry"))
    card.undoRequested.connect(lambda: events.append("undo"))
    card.dry_run_action.trigger()
    card.undo_action.trigger()
    card.copy_action.trigger()
    assert events == ["dry", "undo"]
    assert QApplication.clipboard().text() == "print(1)"

    card.edit_action.setChecked(False)
    assert card.code_edit.isReadOnly()
    card.edit_action.setChecked(True)
    assert not card.code_edit.isReadOnly()
    assert card.edit_button.isChecked()

    card.mark_executed("✔ Ejecutado")
    assert not card.edit_action.isChecked()
    assert card.code_edit.isReadOnly()


def test_code_card_error_primary_button_retries(qapp):
    card = CodeCard("Código", "print(1)", "Editar", "Ejecutar", "axo")
    card.set_state("error")
    assert card.state_badge.text()
    assert card.run_button.text().endswith("Reintentar con este error")
    events = []
    card.retryRequested.connect(lambda: events.append("retry"))
    card.run_button.click()
    assert events == ["retry"]


def test_code_card_new_query_signal_after_execution(qapp):
    card = CodeCard("Código", "print(1)", "Editar", "Ejecutar", "axo")
    card.mark_executed("✔ Ejecutado", count=3)
    card.set_undo_available(3)
    assert card.undo_action.isEnabled()
    events = []
    card.newQueryRequested.connect(lambda: events.append("new"))
    card.run_button.click()
    assert events == ["new"]
    card.set_undo_available(0)
    card.set_state("undone")
    assert not card.undo_action.isEnabled()


def test_code_card_set_translations_refreshes_labels(qapp):
    card = CodeCard("Código", "print(1)", "Editar", "Ejecutar", "axo")
    card.set_translations(
        {
            "state.ready": "> Listo",
            "button.new_query": "＋ Nueva",
            "button.retry": "⟳ Reintentar",
            "badge.editable": "✎ Editable",
        }
    )
    assert card.state_badge.text() == "> Listo"
    card.mark_executed("✔ Hecho")
    assert card.run_button.text() == "＋ Nueva"
    card.set_state("error")
    assert card.run_button.text() == "⟳ Reintentar"
