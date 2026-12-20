import json

from geoai_assistant.memory import (
    MAX_TURNS,
    MEMORY_FILENAME,
    MEMORY_VERSION,
    ConversationMemory,
    project_memory_path,
)


def test_memory_roundtrip_and_attach_layers(tmp_path):
    path = tmp_path / "geoai_memoria.json"
    memory = ConversationMemory(project_path=path)
    memory.add_turn("haz un buffer", code="print(1)", explanation="Listo", ok=True)
    memory.attach_layers(["Buffer_1", "Buffer_2"])
    assert memory.turns[-1]["capas_creadas"] == ["Buffer_1", "Buffer_2"]
    assert memory.saved_in_project is True

    loaded = ConversationMemory(project_path=path)
    assert len(loaded.turns) == 1
    assert loaded.turns[0]["instruccion"] == "haz un buffer"
    assert loaded.turns[0]["capas_creadas"] == ["Buffer_1", "Buffer_2"]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["version"] == MEMORY_VERSION
    assert data["proyecto"] == str(path)
    assert "api_key" not in path.read_text(encoding="utf-8").lower()


def test_memory_keeps_only_last_turns(tmp_path):
    memory = ConversationMemory(project_path=tmp_path / MEMORY_FILENAME)
    for index in range(MAX_TURNS + 4):
        memory.add_turn(f"turno {index}", code="print(1)")
    assert len(memory.turns) == MAX_TURNS
    assert memory.turns[0]["instruccion"] == "turno 4"
    assert memory.turns[-1]["instruccion"] == f"turno {MAX_TURNS + 3}"


def test_memory_clear_deletes_turns_on_disk(tmp_path):
    path = tmp_path / MEMORY_FILENAME
    memory = ConversationMemory(project_path=path)
    memory.add_turn("algo", code="print(1)")
    memory.clear()
    assert memory.turns == []
    assert ConversationMemory(project_path=path).turns == []


def test_memory_trims_long_fields_and_total_history(tmp_path):
    memory = ConversationMemory(project_path=tmp_path / MEMORY_FILENAME)
    for index in range(6):
        memory.add_turn(f"t{index}", code="x" * 2000, explanation="y" * 300, ok=False, error="fallo")
    history = memory.history_for_model()
    assert history
    assert len(history) <= 6
    total = sum(len(t["instruccion"]) + len(t["codigo"]) + len(t["explicacion"]) + len(t["error"]) for t in history)
    assert total <= 6000 + 3000  # the newest turn is always included
    assert len(memory.turns[-1]["codigo"]) <= 4000


def test_memory_refresh_moves_temp_to_project(tmp_path):
    temp = tmp_path / "sesion-1.json"
    project = tmp_path / "proyecto" / MEMORY_FILENAME
    memory = ConversationMemory(temp_path=temp)
    memory.add_turn("algo", code="print(1)")
    assert temp.exists()
    assert memory.saved_in_project is False
    assert memory.refresh_storage(project) is True
    assert project.exists()
    assert not temp.exists()
    assert memory.saved_in_project is True


def test_memory_ignores_corrupt_or_old_files(tmp_path):
    path = tmp_path / MEMORY_FILENAME
    path.write_text("{no es json", encoding="utf-8")
    assert ConversationMemory(project_path=path).turns == []
    path.write_text(json.dumps({"version": 99, "turnos": [{"instruccion": "x"}]}), encoding="utf-8")
    assert ConversationMemory(project_path=path).turns == []


def test_memory_ignores_empty_instructions(tmp_path):
    memory = ConversationMemory(project_path=tmp_path / MEMORY_FILENAME)
    memory.add_turn("   ", code="print(1)")
    assert memory.turns == []


def test_memory_redacts_credentials(tmp_path):
    path = tmp_path / MEMORY_FILENAME
    memory = ConversationMemory(project_path=path)
    memory.add_turn(
        "usa sk-abcdefghijklmnop1234567890 y Bearer eyJhbGciOiJIUzI1NiJ9.abc",
        code="# nvapi-ABCDEFGHIJKLMNOPQRSTUVWXYZ123456",
        explanation="listo",
    )
    raw = path.read_text(encoding="utf-8")
    assert "sk-abcdefghijklmnop1234567890" not in raw
    assert "eyJhbGciOiJIUzI1NiJ9" not in raw
    assert "nvapi-ABCDEFGHIJKLMNOPQRSTUVWXYZ123456" not in raw
    assert "[credencial oculta]" in raw
    loaded = ConversationMemory(project_path=path)
    assert loaded.turns[0]["ok"] is True


def test_memory_record_execution_stores_real_outcome(tmp_path):
    path = tmp_path / MEMORY_FILENAME
    memory = ConversationMemory(project_path=path)
    memory.add_turn("haz un buffer", code="processing.run(...)", explanation="listo")
    memory.record_execution(False, error="NameError: name 'processing' is not defined", created_layers=["capa_parcial"])
    saved = json.loads(path.read_text(encoding="utf-8"))
    turn = saved["turnos"][-1]
    assert turn["ok"] is False
    assert "NameError" in turn["error"]
    assert turn["capas_creadas"] == ["capa_parcial"]
    memory.record_execution(True, created_layers=["Buffer_1"])
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["turnos"][-1]["ok"] is True
    assert saved["turnos"][-1]["error"] == ""
    assert saved["turnos"][-1]["capas_creadas"] == ["Buffer_1"]


def test_project_memory_path_without_project_is_none():
    # The test stub QgsProject has no instance(); it must degrade to temp.
    assert project_memory_path() is None
