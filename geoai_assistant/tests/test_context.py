from unittest.mock import Mock

from geoai_assistant.context import collect_context, format_context


def test_collect_context_from_mock_project():
    crs = Mock()
    crs.authid.return_value = "EPSG:4326"
    layer = Mock()
    layer.name.return_value = "roads"
    layer.type.return_value = "Vector"
    layer.crs.return_value = crs
    layer.featureCount.return_value = 12
    layer.selectedFeatureCount.return_value = 2
    project = Mock()
    project.mapLayers.return_value = {"1": layer}
    project.crs.return_value = crs
    iface = Mock()
    iface.activeLayer.return_value = layer
    result = collect_context(iface, project)
    assert result["active_layer"] == "roads"
    assert result["layers"][0]["features"] == 12
    assert "selección=2" in format_context(result)


def test_context_includes_project_identity_fields_and_active_marker():
    crs = Mock()
    crs.authid.return_value = "EPSG:32614"
    crs.description.return_value = "WGS 84 / UTM zone 14N"
    field = Mock()
    field.name.return_value = "colonia"
    field.typeName.return_value = "String"
    layer = Mock()
    layer.name.return_value = "colonias"
    layer.id.return_value = "colonias_1"
    layer.type.return_value = "Vector"
    layer.providerType.return_value = "ogr"
    layer.crs.return_value = crs
    layer.fields.return_value = [field]
    layer.featureCount.return_value = 1800
    layer.selectedFeatureCount.return_value = 4
    layer.isVisible.return_value = True
    project = Mock()
    project.mapLayers.return_value = {"colonias_1": layer}
    project.crs.return_value = crs
    project.title.return_value = "Siniestralidad CDMX"
    project.fileName.return_value = "D:/datos/mapa_siniestralidad_cdmx.qgz"
    project.metadata.return_value = None
    iface = Mock()
    iface.activeLayer.return_value = layer

    result = collect_context(iface, project)
    assert result["project_title"] == "Siniestralidad CDMX"
    assert result["project_file"] == "mapa_siniestralidad_cdmx.qgz"
    assert result["layers"][0]["fields"] == ["colonia:String"]
    assert result["layers"][0]["active"] is True

    text = format_context(result)
    assert "Proyecto: Siniestralidad CDMX — mapa_siniestralidad_cdmx.qgz" in text
    assert "colonias ← ACTIVA" in text
    assert "campos=colonia:String" in text
    assert "id=colonias_1" in text
