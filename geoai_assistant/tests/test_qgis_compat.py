import pytest

from geoai_assistant.qgis_compat import (
    normalize_generated_code,
    qgsfields_misuse,
    rewrite_legacy_algorithms,
    rewrite_qgis3_compat,
    rewrite_qgsfields,
)


def test_rewrite_qgsfields_name_with_index_becomes_at():
    code = "fields = layer.fields()\nname = fields.name(0)"
    rewritten = rewrite_qgsfields(code)
    assert "fields.at(0).name()" in rewritten
    assert "fields.name(0)" not in rewritten


def test_rewrite_qgsfields_name_without_arguments_becomes_names():
    code = "fields = layer.fields()\nnames = fields.name()"
    rewritten = rewrite_qgsfields(code)
    assert "fields.names()" in rewritten
    assert "fields.name()" not in rewritten


def test_rewrite_qgsfields_follows_aliases():
    code = "campos = capa.fields()\notros = campos\nnombre = otros.name(i)"
    rewritten = rewrite_qgsfields(code)
    assert "otros.at(i).name()" in rewritten


def test_rewrite_qgsfields_leaves_field_objects_untouched():
    code = "for campo in layer.fields():\n    nombre = campo.name()\n"
    assert rewrite_qgsfields(code) == code


def test_rewrite_qgsfields_leaves_other_objects_untouched():
    code = "nombre = persona.name()\nvalor = objeto.name(2)"
    assert rewrite_qgsfields(code) == code


def test_rewrite_qgsfields_returns_invalid_source_unchanged():
    code = "def broken(:"
    assert rewrite_qgsfields(code) == code


def test_qgsfields_misuse_reports_line_and_arguments():
    code = "fields = layer.fields()\na = fields.name(0)\nb = fields.name()"
    assert qgsfields_misuse(code) == [(2, True), (3, False)]
    assert qgsfields_misuse("nombre = persona.name()") == []


@pytest.mark.parametrize(
    "call,expected",
    [
        ('processing.run("qgs:buffer", {})', 'processing.run("native:buffer", {})'),
        ('processing.run("qgis:buffer", {})', 'processing.run("native:buffer", {})'),
    ],
)
def test_rewrite_legacy_algorithms(call, expected):
    assert rewrite_legacy_algorithms(call) == expected


def test_rewrite_qgis3_compat_project_helpers():
    code = "layers = QgsProject.instance().layers()\nfound = QgsProject.instance().layersByName('a')"
    rewritten = rewrite_qgis3_compat(code)
    assert "list(QgsProject.instance().mapLayers().values())" in rewritten
    assert "QgsProject.instance().mapLayersByName('a')" in rewritten


def test_normalize_generated_code_combines_every_rewrite():
    code = (
        "from qgis.core import QgsProject\n"
        "processing.run('qgs:buffer', {})\n"
        "layers = QgsProject.instance().layers()\n"
        "fields = layers[0].fields()\n"
        "name = fields.name(0)\n"
    )
    rewritten = normalize_generated_code(code)
    assert "native:buffer" in rewritten
    assert "mapLayers().values()" in rewritten
    assert "fields.at(0).name()" in rewritten
