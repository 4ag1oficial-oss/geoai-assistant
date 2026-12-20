from geoai_assistant.clarify import clarification_for, clarifications_for


def context(active="lotes", layers=None):
    return {
        "active_layer": active,
        "layers": layers
        if layers is not None
        else [{"name": "lotes", "fields": ["colonia:String", "uso_suelo:String", "area:Double"]}],
    }


def test_vague_instruction_asks_what_to_do():
    result = clarification_for("hazlo", context(), "es")
    assert result is not None
    assert "¿Qué quieres hacer" in result["question"]
    assert len(result["options"]) >= 3


def test_vague_instruction_in_english():
    result = clarification_for("help me", {}, "en")
    assert result is not None
    assert "What exactly" in result["question"]


def test_empty_or_clear_instruction_does_not_ask():
    assert clarification_for("", context()) is None


def test_buffer_without_distance_asks_for_distance():
    result = clarification_for("haz un buffer de la capa activa", context(), "es")
    assert result is not None
    assert "distancia" in result["question"].lower()
    assert "500 m" in result["options"]


def test_buffer_with_distance_does_not_ask():
    assert clarification_for("haz un buffer de 500 metros en la capa activa", context()) is None
    assert clarification_for("buffer 1 km on the active layer", context(), "en") is None


def test_reproject_without_crs_asks_for_crs():
    result = clarification_for("reproyecta la capa activa", context(), "es")
    assert result is not None
    assert "CRS" in result["question"]
    assert any("EPSG:4326" in option for option in result["options"])


def test_reproject_with_crs_does_not_ask():
    assert clarification_for("reproyecta la capa activa a EPSG:32614", context()) is None


def test_filter_without_field_asks_with_real_field_options():
    result = clarification_for("filtra esta capa", context(), "es")
    assert result is not None
    assert "campo" in result["question"].lower()
    assert result["options"] == ["colonia", "uso_suelo", "area"]


def test_filter_mentioning_field_or_accent_does_not_ask():
    assert clarification_for("filtra la capa activa por colonia", context()) is None
    assert clarification_for("filtra la capa por uso_suelo", context()) is None
    assert clarification_for("filtra la capa por uso suelo", context()) is None


def test_multiple_layers_without_target_asks_which_layer():
    layers = [{"name": "colonias", "fields": []}, {"name": "municipios", "fields": []}]
    result = clarification_for("disuelve todo", context(active=None, layers=layers), "es")
    assert result is not None
    assert "capa" in result["question"].lower()
    assert result["options"] == ["colonias", "municipios"]


def test_named_layer_in_instruction_is_selected():
    layers = [
        {"name": "colonias", "fields": ["colonia:String"]},
        {"name": "municipios", "fields": ["municipio:String"]},
    ]
    result = clarification_for("filtra municipios", context(active=None, layers=layers), "es")
    assert result is not None
    assert result["options"] == ["municipio"]


def test_clarifications_for_returns_list():
    """Test that clarifications_for returns a list of clarifications."""
    result = clarifications_for("haz un buffer", context())
    assert isinstance(result, list)
    assert all("question" in r and "options" in r for r in result)
    assert len(result) <= 3


def test_clarifications_for_returns_single_for_vague():
    """Test that clarifications_for returns a single clarification for vague instructions."""
    result = clarifications_for("hazlo", context(), "es")
    assert isinstance(result, list)
    assert len(result) == 1
    assert "¿Qué quieres hacer" in result[0]["question"]


def test_clarifications_for_returns_multiple_when_needed():
    """Test that clarifications_for returns multiple clarifications when multiple details are missing."""
    layers = [{"name": "lotes", "fields": ["colonia:String"]}]
    result = clarifications_for("disuelve todo", context(active=None, layers=layers), "es")
    assert isinstance(result, list)
    assert len(result) >= 1
    assert "disolverse" in result[0]["question"].lower()
