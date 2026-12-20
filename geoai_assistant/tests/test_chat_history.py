from pathlib import Path
from types import SimpleNamespace

from geoai_assistant.chat_history import ChatHistoryStore
from geoai_assistant.clarify import is_small_talk
from geoai_assistant.llm_client import LLMClient
from geoai_assistant.personality import Personality
from geoai_assistant.prompts import looks_like_code


def test_small_talk_detection():
    assert is_small_talk("Hola cómo estás") is True
    assert is_small_talk("Buenos días") is True
    assert is_small_talk("gracias!") is True
    assert is_small_talk("¿quién eres?") is True
    assert is_small_talk("hello, how are you?") is True
    # Real QGIS operations are never small talk.
    assert is_small_talk("Hola, crea un buffer de 500 m en la capa activa") is False
    assert is_small_talk("filtra la capa por el campo colonia") is False
    assert is_small_talk("disuelve las geometrías") is False
    assert is_small_talk("") is False


def test_looks_like_code():
    assert looks_like_code("from qgis.core import QgsProject\n...") is True
    assert looks_like_code("print('ok')") is True
    assert looks_like_code("capa = QgsVectorLayer('Point', 'x', 'memory')") is True
    assert looks_like_code("¡Hola! Soy AXO, ¿en qué te ayudo?") is False
    assert looks_like_code("Claro, con gusto te explico.") is False


def test_llm_conversational_response_does_not_become_code(monkeypatch):
    import geoai_assistant.llm_client as llm_module

    def fail_preflight(code):  # pragma: no cover - must never be called
        raise AssertionError("preflight must not run on conversational text")

    monkeypatch.setattr(llm_module, "preflight", fail_preflight)
    mock = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(
                    choices=[
                        SimpleNamespace(message=SimpleNamespace(content="¡Hola! Soy AXO, estoy listo para ayudarte."))
                    ]
                )
            )
        )
    )
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")
    result = client.generate("Hola cómo estás", "", Personality.TECHNICAL, language="es")
    assert result["code"] == ""
    assert result["conversational"] is True
    assert "Hola" in result["explanation"] or "AXO" in result["explanation"]


def test_chat_history_persists_renames_and_deletes(tmp_path):
    path = tmp_path / "historial" / "chats.json"
    store = ChatHistoryStore(path=path)
    chat = store.new_chat()
    store.add_message(chat["id"], "user", "Tú", "crea un buffer en la capa activa")
    store.add_message(chat["id"], "assistant", "AXO", "Aquí tienes el código")
    store.set_turns(chat["id"], [{"instruccion": "crea un buffer", "codigo": "print('ok')"}])
    assert path.exists()

    reloaded = ChatHistoryStore(path=path)
    saved = reloaded.get(chat["id"])
    assert saved is not None
    assert saved["titulo"].startswith("crea un buffer")
    assert len(saved["mensajes"]) == 2
    assert len(saved["turnos"]) == 1
    assert reloaded.rename(chat["id"], "Buffer activo") is True
    assert reloaded.get(chat["id"])["titulo"] == "Buffer activo"
    assert reloaded.delete(chat["id"]) is True
    assert reloaded.get(chat["id"]) is None
    assert ChatHistoryStore(path=path).get(chat["id"]) is None


def test_chat_history_redacts_credentials(tmp_path):
    store = ChatHistoryStore(path=Path(tmp_path) / "chats.json")
    chat = store.new_chat()
    store.add_message(chat["id"], "user", "Tú", "mi key es sk-abcdefghijklmnop")
    assert "sk-abcdefghijklmnop" not in store.get(chat["id"])["mensajes"][0]["text"]


def test_chat_history_tolerates_corrupt_file(tmp_path):
    path = tmp_path / "chats.json"
    path.write_text("{no es json", encoding="utf-8")
    store = ChatHistoryStore(path=path)
    assert store.chats == []
