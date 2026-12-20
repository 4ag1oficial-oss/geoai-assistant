from geoai_assistant.suggestions import GENERIC_PRESETS, _is_geographic, suggest_presets


def context(geometry="polígono", crs="EPSG:32614", selected=0, raster=False):
    layers = [{"name": "activa", "geometry": geometry, "selected": selected, "type": "vector"}]
    if raster:
        layers.append({"name": "dem", "type": "raster"})
    return {"active_layer": "activa", "crs": crs, "layers": layers}


def test_no_active_layer_has_no_suggestions():
    assert suggest_presets({}) == []
    assert suggest_presets({"layers": []}) == []


def test_polygon_suggestions_depend_on_context():
    keys = suggest_presets(context("polígono", "EPSG:32614", raster=True))
    assert keys[:3] == ["buffer", "dissolve", "areas"]
    assert "zonal" in keys
    assert len(keys) <= 5
    assert set(keys) <= set(GENERIC_PRESETS)


def test_geographic_crs_adds_reproject_for_polygon():
    keys = suggest_presets(context("polígono", "EPSG:4326"))
    assert "reproject" in keys
    assert _is_geographic("EPSG:4326") is True
    assert _is_geographic("EPSG:32614") is False


def test_selection_prioritizes_filter():
    keys = suggest_presets(context("punto", "EPSG:32614", selected=4))
    assert keys[0] == "buffer"
    assert keys[1] == "filter"


def test_line_and_point_suggestions():
    line = suggest_presets(context("línea", "EPSG:32614"))
    point = suggest_presets(context("punto", "EPSG:32614"))
    assert line[:2] == ["buffer", "dissolve"]
    assert point[0] == "buffer"
    assert "filter" in point


def test_limit_and_known_presets():
    for geometry in ("polígono", "línea", "punto", "desconocida"):
        keys = suggest_presets(context(geometry, "EPSG:4326", raster=True, selected=2))
        assert 1 <= len(keys) <= 5
        assert set(keys) <= set(GENERIC_PRESETS)
        assert len(keys) == len(set(keys))
