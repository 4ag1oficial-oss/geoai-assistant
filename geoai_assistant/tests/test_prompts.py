from geoai_assistant.personality import Personality
from geoai_assistant.prompts import BASE_SYSTEM_PROMPT, build_system_prompt, parse_clarifications, split_response


def test_split_response_handles_crlf_and_long_dashes():
    code, explanation = split_response("print(1)\r\n----\r\nhola")
    assert code == "print(1)"
    assert explanation == "hola"


def test_split_response_strips_code_fence():
    code, explanation = split_response("```python\nprint(1)\n```")
    assert code == "print(1)"
    assert explanation == ""


def test_prompt_forbids_console_input_and_requires_imports():
    assert "input()" in BASE_SYSTEM_PROMPT
    assert "Importa explícitamente" in BASE_SYSTEM_PROMPT
    assert "iface.activeLayer()" in BASE_SYSTEM_PROMPT
    assert "native:" in BASE_SYSTEM_PROMPT
    assert "qgs:" in BASE_SYSTEM_PROMPT  # explicitly forbidden


def test_prompt_documents_qgis3_project_api():
    assert "mapLayers().values()" in BASE_SYSTEM_PROMPT
    assert "mapLayersByName" in BASE_SYSTEM_PROMPT
    assert "NO tiene `.layers()`" in BASE_SYSTEM_PROMPT
    assert "qgis.PyQt.QtCore" in BASE_SYSTEM_PROMPT


def test_system_prompt_keeps_context_and_language():
    prompt = build_system_prompt("CAPA: calles", Personality.MEXICAN, "en")
    assert "CAPA: calles" in prompt
    assert "ONLY in English" in prompt


def test_prompt_documents_clarification_protocol_and_version_safety():
    assert "PREGUNTAS DE ACLARACIÓN" in BASE_SYSTEM_PROMPT
    assert '"questions"' in BASE_SYSTEM_PROMPT
    assert "multiple" in BASE_SYSTEM_PROMPT
    assert "COMPATIBILIDAD ENTRE VERSIONES DE QGIS" in BASE_SYSTEM_PROMPT


def test_parse_clarifications_reads_model_json():
    payload = (
        '{"questions":[{"header":"Capa","question":"¿Sobre qué capa?","options":["lotes","calles"],"multiple":false}]}'
    )
    assert parse_clarifications(payload) == [
        {
            "header": "Capa",
            "question": "¿Sobre qué capa?",
            "options": ["lotes", "calles"],
            "multiple": False,
        }
    ]


def test_parse_clarifications_accepts_fences_and_keeps_all_options():
    payload = (
        '```json\n{"questions":[{"question":"Campos","options":["a","b","c","d","e","f","g"],"multiple":true}]}\n```'
    )
    questions = parse_clarifications(payload)
    assert len(questions) == 1
    assert questions[0]["options"] == ["a", "b", "c", "d", "e", "f", "g"]
    assert questions[0]["multiple"] is True


def test_parse_clarifications_ignores_code_and_plain_text():
    assert parse_clarifications("print('hola')") == []
    assert parse_clarifications("") == []
    assert parse_clarifications('{"questions": []}') == []
    assert parse_clarifications('{"questions":[{"question":""}]}') == []
