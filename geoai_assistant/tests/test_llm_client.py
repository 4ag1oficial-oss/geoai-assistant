from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from geoai_assistant.llm_client import GenerationCancelled, LLMClient, LLMError, normalize_endpoint
from geoai_assistant.personality import Personality


def response(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def test_payload_and_split_response():
    mock = Mock()
    mock.chat.completions.create.return_value = response("print('ok')\n---\n¡Listo!")
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock)
    result = client.generate("haz algo", "capas=1", Personality.TECHNICAL, language="es")
    payload = mock.chat.completions.create.call_args.kwargs
    assert payload["model"] == "model"
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][1]["content"] == "haz algo"
    assert "únicamente en español" in payload["messages"][0]["content"]
    assert result["code"] == "print('ok')"
    assert result["explanation"] == "¡Listo!"


def test_english_generation_uses_english_prompt():
    mock = Mock()
    mock.chat.completions.create.return_value = response("print('ok')\n---\nDone!")
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="en")
    client.generate("do something", "layers=1", Personality.TECHNICAL)
    system = mock.chat.completions.create.call_args.kwargs["messages"][0]["content"]
    assert "ONLY in English" in system


def test_empty_instruction_rejected():
    with pytest.raises(LLMError):
        LLMClient("key", "https://example.invalid", "model", Mock()).generate(" ", language="es")


def test_api_error_is_readable():
    mock = Mock()
    mock.chat.completions.create.side_effect = RuntimeError("network down")
    with pytest.raises(LLMError, match="network down"):
        LLMClient("key", "https://example.invalid", "model", mock, language="es").generate("haz algo", language="es")


def test_retired_model_410_is_explained():
    mock = Mock()
    error = RuntimeError("gone")
    error.status_code = 410
    mock.chat.completions.create.side_effect = error
    client = LLMClient("key", "https://example.invalid", "retired/model", mock, language="es")
    with pytest.raises(LLMError, match="HTTP 410") as caught:
        client.generate("haz algo")
    assert "retirado" in str(caught.value)


def test_retired_model_410_is_explained_in_english():
    mock = Mock()
    error = RuntimeError("gone")
    error.status_code = 410
    mock.chat.completions.create.side_effect = error
    client = LLMClient("key", "https://example.invalid", "retired/model", mock, language="en")
    with pytest.raises(LLMError, match="HTTP 410") as caught:
        client.generate("do it")
    assert "retired" in str(caught.value)


def test_missing_api_key_message_follows_language():
    with pytest.raises(LLMError, match="Set an API key"):
        LLMClient("", "https://example.invalid", "model", language="en").generate("do it")


def test_list_models_returns_sorted_ids():
    mock = Mock()
    mock.models.list.return_value = [SimpleNamespace(id="z/model"), SimpleNamespace(id="a/model")]
    assert LLMClient("key", "https://example.invalid", "model", mock).list_models() == [
        "a/model",
        "z/model",
    ]


def test_test_connection_uses_one_token():
    mock = Mock()
    mock.chat.completions.create.return_value = response("OK")
    assert LLMClient("key", "https://example.invalid", "model", mock).test_connection()
    assert mock.chat.completions.create.call_args.kwargs["max_tokens"] == 1


def test_normalize_endpoint_adds_scheme_and_v1():
    assert normalize_endpoint("integrate.api.nvidia.com") == "https://integrate.api.nvidia.com/v1"
    assert normalize_endpoint("integrate.api.nvidia.com/v1/") == "https://integrate.api.nvidia.com/v1"


def test_normalize_endpoint_strips_chat_completions():
    assert normalize_endpoint("https://host.example/v1/chat/completions") == "https://host.example/v1"
    assert normalize_endpoint("https://host.example/v1/chat/completions/") == "https://host.example/v1"


def test_normalize_endpoint_keeps_version_suffix():
    assert normalize_endpoint("https://host.example/api/v2") == "https://host.example/api/v2"


def test_400_error_mentions_invalid_request():
    mock = Mock()
    error = RuntimeError("bad request")
    error.status_code = 400
    mock.chat.completions.create.side_effect = error
    client = LLMClient("key", "https://example.invalid/v1", "missing/model", mock, language="es")
    with pytest.raises(LLMError, match="HTTP 400") as caught:
        client.generate("haz algo")
    assert "missing/model" in str(caught.value)


def test_timeout_error_is_friendly():
    mock = Mock()

    class APITimeoutError(RuntimeError):
        pass

    mock.chat.completions.create.side_effect = APITimeoutError("timed out")
    client = LLMClient("key", "https://example.invalid/v1", "model", mock, language="es")
    with pytest.raises(LLMError) as caught:
        client.generate("haz algo")
    assert "tardó demasiado" in str(caught.value)


def test_connection_error_is_friendly():
    mock = Mock()

    class APIConnectionError(RuntimeError):
        pass

    mock.chat.completions.create.side_effect = APIConnectionError("boom")
    client = LLMClient("key", "https://example.invalid/v1", "model", mock, language="en")
    with pytest.raises(LLMError) as caught:
        client.generate("do it")
    assert "could not connect" in str(caught.value)


def test_repair_loop_fixes_bad_code(monkeypatch):
    import geoai_assistant.llm_client as lc

    calls = {"n": 0}
    bad = [{"level": "error", "line": 1, "message": "algoritmo inventado", "suggestion": None}]

    def fake_preflight(code):
        calls["n"] += 1
        return bad if calls["n"] == 1 else []

    monkeypatch.setattr(lc, "preflight", fake_preflight)
    mock = Mock()
    mock.chat.completions.create.side_effect = [
        response("processing.run('native:bufr', {})\n---\nmalo"),
        response("processing.run('native:buffer', {})\n---\nbueno"),
    ]
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")
    result = client.generate("haz un buffer", "capas=1", Personality.TECHNICAL, language="es")
    assert result["repairs"] == 1
    assert "native:buffer" in result["code"]
    second_messages = mock.chat.completions.create.call_args_list[1].kwargs["messages"]
    assert second_messages[2]["role"] == "assistant"
    assert "algoritmo inventado" in second_messages[3]["content"]


def test_no_repair_when_code_is_clean(monkeypatch):
    import geoai_assistant.llm_client as lc

    monkeypatch.setattr(lc, "preflight", lambda code: [])
    mock = Mock()
    mock.chat.completions.create.return_value = response("print('ok')\n---\nlisto")
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")
    result = client.generate("haz algo", language="es")
    assert result["repairs"] == 0
    assert mock.chat.completions.create.call_count == 1


def test_retries_without_temperature_when_rejected():
    mock = Mock()
    error = RuntimeError("temperature is not supported")
    error.status_code = 400

    def create(**kwargs):
        if "temperature" in kwargs:
            raise error
        return response("print('ok')\n---\nDone!")

    mock.chat.completions.create.side_effect = create
    client = LLMClient("key", "https://example.invalid/v1", "model", mock, language="en")
    result = client.generate("do it")
    assert result["code"] == "print('ok')"


def test_history_is_sent_between_system_and_instruction(monkeypatch):
    import geoai_assistant.llm_client as lc

    monkeypatch.setattr(lc, "preflight", lambda code: [])
    mock = Mock()
    mock.chat.completions.create.return_value = response("print('nuevo')\n---\nListo")
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")
    history = [
        {
            "instruccion": "haz un buffer",
            "codigo": "print('viejo')",
            "explicacion": "Hecho",
            "ok": True,
            "error": "",
        },
        {"instruccion": "algo falló", "codigo": "", "explicacion": "", "ok": False, "error": "NameError"},
    ]
    client.generate("ahora disuelve", "capas=2", history=history)
    messages = mock.chat.completions.create.call_args.kwargs["messages"]
    assert [m["role"] for m in messages] == [
        "system",
        "user",
        "assistant",
        "user",
        "assistant",
        "user",
    ]
    assert messages[1]["content"] == "haz un buffer"
    assert "print('viejo')" in messages[2]["content"]
    assert "Hecho" in messages[2]["content"]
    assert messages[4]["content"].startswith("ERROR: NameError")
    assert messages[5]["content"] == "ahora disuelve"


def test_history_repair_keeps_prior_turns(monkeypatch):
    import geoai_assistant.llm_client as lc

    calls = {"n": 0}

    def fake_preflight(code):
        calls["n"] += 1
        return [{"level": "error", "line": 1, "message": "malo", "suggestion": None}] if calls["n"] == 1 else []

    monkeypatch.setattr(lc, "preflight", fake_preflight)
    mock = Mock()
    mock.chat.completions.create.side_effect = [
        response("procesar()\n---\nmalo"),
        response("print('bien')\n---\nbueno"),
    ]
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")
    client.generate("hazlo", history=[{"instruccion": "antes", "codigo": "print('a')", "ok": True}])
    repair_messages = mock.chat.completions.create.call_args_list[1].kwargs["messages"]
    assert repair_messages[1]["content"] == "antes"
    assert repair_messages[2]["role"] == "assistant"
    assert repair_messages[-2]["role"] == "assistant"


def test_cancel_during_request_raises_generation_cancelled():
    mock = Mock()
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")

    def create(**kwargs):
        client.cancel()
        return response("print('tarde')\n---\nTarde")

    mock.chat.completions.create.side_effect = create
    with pytest.raises(GenerationCancelled):
        client.generate("haz algo")
    mock.chat.completions.create.assert_called_once()


def test_cancel_wrapped_exception_is_cancelled_not_error():
    mock = Mock()
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")

    def create(**kwargs):
        client.cancel()
        raise RuntimeError("closed")

    mock.chat.completions.create.side_effect = create
    with pytest.raises(GenerationCancelled):
        client.generate("haz algo")


def test_cancelled_client_does_not_call_api():
    mock = Mock()
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")
    client.cancel()
    assert client.cancelled is True
    with pytest.raises(GenerationCancelled):
        client.generate("haz algo")
    mock.chat.completions.create.assert_not_called()


def test_history_with_execution_error_exposes_it_to_the_model():
    from geoai_assistant.llm_client import _history_messages

    messages = _history_messages(
        [
            {
                "instruccion": "haz un buffer",
                "codigo": "processing.run('x', {})",
                "explicacion": "Listo",
                "error": "NameError: name 'processing' is not defined",
                "ok": False,
            }
        ]
    )
    assert messages[0]["content"] == "haz un buffer"
    assert "processing.run('x', {})" in messages[1]["content"]
    assert "ERROR AL EJECUTAR EN QGIS: NameError" in messages[1]["content"]


def test_connection_error_mentions_offline_install():
    mock = Mock()

    class APIConnectionError(RuntimeError):
        pass

    mock.chat.completions.create.side_effect = APIConnectionError("boom")
    client = LLMClient("key", "https://example.invalid/v1", "model", mock, language="es")
    with pytest.raises(LLMError) as caught:
        client.generate("haz algo")
    assert "sin internet" in str(caught.value)


def test_cancel_closes_underlying_client():
    mock = Mock()
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")
    client.cancel()
    mock.close.assert_called_once()


def test_generated_qgsfields_code_is_normalized(monkeypatch):
    import geoai_assistant.llm_client as lc

    seen = []
    monkeypatch.setattr(lc, "preflight", lambda code: seen.append(code) or [])
    mock = Mock()
    mock.chat.completions.create.return_value = response("fields = layer.fields()\nname = fields.name(0)\n---\nListo")
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")
    result = client.generate("filtra la capa", "capas=1", Personality.TECHNICAL, language="es")
    assert "fields.at(0).name()" in result["code"]
    assert "fields.at(0).name()" in seen[0]


def test_repaired_qgsfields_code_is_normalized(monkeypatch):
    import geoai_assistant.llm_client as lc

    calls = {"n": 0}

    def fake_preflight(code):
        calls["n"] += 1
        return [{"level": "error", "line": 1, "message": "malo", "suggestion": None}] if calls["n"] == 1 else []

    monkeypatch.setattr(lc, "preflight", fake_preflight)
    mock = Mock()
    mock.chat.completions.create.side_effect = [
        response("print('malo')\n---\nmalo"),
        response("fields = layer.fields()\nnombre = fields.name(1)\n---\ncorregido"),
    ]
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock, language="es")
    result = client.generate("filtra la capa", "capas=1", Personality.TECHNICAL, language="es")
    assert result["repairs"] == 1
    assert "fields.at(1).name()" in result["code"]


def test_generate_returns_structured_clarifications():
    mock = Mock()
    mock.chat.completions.create.return_value = response(
        '{"questions":[{"header":"Distancia","question":"¿Qué distancia?",'
        '"options":["100 m","500 m"],"multiple":false}]}'
    )
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock)
    result = client.generate("haz un buffer", "capas=1", Personality.TECHNICAL, language="es")
    assert result["clarification"] is True
    assert result["code"] == ""
    assert result["questions"][0]["options"] == ["100 m", "500 m"]


def test_generate_conversational_has_empty_questions():
    mock = Mock()
    mock.chat.completions.create.return_value = response("¡Hola! ¿En qué te ayudo?")
    client = LLMClient("secret", "https://example.invalid/v1", "model", mock)
    result = client.generate("hola", "", Personality.TECHNICAL, language="es")
    assert result["questions"] == []
    assert result.get("conversational") is True
