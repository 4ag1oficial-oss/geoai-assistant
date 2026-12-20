from geoai_assistant.qgis_catalog import select_algorithm_ids


def test_select_falls_back_without_registry(monkeypatch):
    monkeypatch.setattr("geoai_assistant.qgis_catalog.algorithm_ids", lambda: None)
    ids = select_algorithm_ids("haz un buffer")
    assert "native:buffer" in ids


def test_select_filters_to_registry_and_matches_keywords():
    registry = {"native:buffer", "native:dissolve", "gdal:slope", "fake:notreal"}
    selected = select_algorithm_ids("quiero un buffer y una pendiente", ids=registry)
    assert "native:buffer" in selected
    assert "gdal:slope" in selected
    assert "fake:notreal" not in selected


def test_select_respects_limit():
    registry = {f"native:alg{i:03d}" for i in range(200)}
    selected = select_algorithm_ids("native", limit=80, ids=registry)
    assert len(selected) == 80
