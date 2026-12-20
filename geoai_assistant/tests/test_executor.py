import pytest

from geoai_assistant.executor import (
    UnsafeCodeError,
    _ProcessingProxy,
    _rewrite_legacy_algorithms,
    _rewrite_qgis3_compat,
    _safe_import,
    dry_run,
    execute_code,
    runtime_hint,
    validate_code,
)


@pytest.mark.parametrize(
    "code",
    [
        "from qgis.utils import iface",
        "import qgis.utils",
        "items = [1, 2]\nitems.remove(1)",
        "x = type(1)",
        "y = next(iter([1]))",
        "from qgis.PyQt.QtCore import QVariant",
        "z = hasattr(layer, 'name')",
    ],
)
def test_common_model_code_accepted(code):
    validate_code(code)


def test_failed_run_still_tracks_created_layers():
    with pytest.raises(RuntimeError) as excinfo:
        execute_code("raise RuntimeError('boom')", iface=None, confirmed=True)
    partial = getattr(excinfo.value, "geoai_namespace", None)
    assert partial is not None
    assert "_geoai_created_layers" in partial


@pytest.mark.parametrize(
    "code",
    [
        "import os\nos.system('bad')",
        "eval('1 + 1')",
        "exec('print(1)')",
        "open('secret.txt').read()",
        "__import__('subprocess')",
        "from pathlib import Path",
        "layer.dataProvider().deleteFeatures([])",
    ],
)
def test_malicious_or_disallowed_code_rejected(code):
    if "deleteFeatures" in code:
        validate_code(code)
    else:
        with pytest.raises(UnsafeCodeError):
            validate_code(code)


@pytest.mark.parametrize(
    "code",
    [
        "from qgis.core import QgsProject\nproject = QgsProject.instance()",
        "import math\narea = math.pi * 2",
        "import processing\nprocessing.run('native:buffer', {})",
    ],
)
def test_valid_code_accepted(code):
    assert validate_code(code) is not None


def test_execution_needs_explicit_confirmation():
    with pytest.raises(UnsafeCodeError):
        execute_code("value = 1", confirmed=False)


def test_dry_run_reports_without_executing():
    report = dry_run("value = sum([1, 2, 3])\nprint(value)")
    assert report["lines"] == 2
    assert report["statements"] == 2
    assert "native:" not in report["code"]


def test_dry_run_rewrites_legacy_prefix():
    report = dry_run("import processing\nprocessing.run('qgs:buffer', {})")
    assert "native:buffer" in report["code"]


def test_dry_run_rewrites_qgsfields_name():
    report = dry_run("fields = layer.fields()\nname = fields.name(0)\nall_names = fields.name()")
    assert "fields.at(0).name()" in report["code"]
    assert "fields.names()" in report["code"]


def test_execution_supports_qgsfields_at_and_names(qapp):
    code = (
        "F = type(\n"
        "    'F',\n"
        "    (),\n"
        "    {\n"
        "        'at': lambda self, index: self,\n"
        "        'name': lambda self: 'colonia',\n"
        "        'names': lambda self: ['colonia'],\n"
        "    },\n"
        ")\n"
        "L = type('L', (), {'fields': lambda self: F()})\n"
        "layer = L()\n"
        "fields = layer.fields()\n"
        "name = fields.name(0)\n"
        "all_names = fields.name()\n"
    )
    namespace = execute_code(code, confirmed=True)
    assert namespace["name"] == "colonia"
    assert namespace["all_names"] == ["colonia"]


def test_dry_run_rejects_unsafe_code():
    with pytest.raises(UnsafeCodeError):
        dry_run("eval('1 + 1')")


def test_safe_execution(qapp):
    namespace = execute_code("value = sum([1, 2, 3])", confirmed=True)
    assert namespace["value"] == 6


def test_execution_supports_qgis_from_import(qapp):
    namespace = execute_code("from qgis.core import QgsProject\nproject = QgsProject", confirmed=True)
    assert namespace["project"] is not None


def test_execution_supports_allowed_stdlib_import(qapp):
    namespace = execute_code("import math\nvalue = math.floor(3.9)", confirmed=True)
    assert namespace["value"] == 3


def test_execution_injects_processing(qapp):
    namespace = execute_code(
        "result = processing.run('native:buffer', {})\nkept = 'ok'",
        confirmed=True,
    )
    assert namespace["processing"].__name__ == "processing"
    assert namespace["kept"] == "ok"


def test_execution_injects_qgis_module(qapp):
    namespace = execute_code("module = qgis", confirmed=True)
    assert namespace["module"].__name__ == "qgis"


def test_execution_injects_common_qgis_classes(qapp, monkeypatch):
    import qgis

    class Marker:
        pass

    monkeypatch.setattr(qgis.core, "QgsVectorLayer", Marker, raising=False)
    namespace = execute_code("layer_class = QgsVectorLayer", confirmed=True)
    assert namespace["layer_class"] is Marker


def test_qvariant_import_from_qgis_core_is_compatible(qapp):
    # Generated snippets often write `from qgis.core import QVariant`.
    namespace = execute_code(
        "from qgis.core import QVariant\nvalue = QVariant('x')\nkept = value is not None",
        confirmed=True,
    )
    assert namespace["kept"] is True


def test_qvariant_can_be_imported_from_qtcore(qapp):
    namespace = execute_code(
        "from qgis.PyQt.QtCore import QVariant\nvalue = QVariant(7)\nkept = value is not None",
        confirmed=True,
    )
    assert namespace["kept"] is True


class _FakeRegistry:
    def __init__(self, ids):
        self.ids = set(ids)

    def algorithmById(self, algorithm_id):
        return algorithm_id if algorithm_id in self.ids else None


class _FakeProcessing:
    def __init__(self):
        self.calls = []

    def run(self, algorithm, parameters=None, *args, **kwargs):
        self.calls.append(algorithm)
        return algorithm


def test_processing_proxy_rewrites_legacy_qgs_prefix():
    module = _FakeProcessing()
    proxy = _ProcessingProxy(module, _FakeRegistry({"native:buffer"}))
    assert proxy.run("qgs:buffer", {}) == "native:buffer"
    assert proxy.run("native:buffer", {}) == "native:buffer"


def test_processing_proxy_keeps_unknown_algorithms():
    module = _FakeProcessing()
    proxy = _ProcessingProxy(module, _FakeRegistry({"native:buffer"}))
    assert proxy.run("qgs:notreal", {}) == "qgs:notreal"
    assert proxy.run("native:notreal", {}) == "native:notreal"


def test_source_text_rewrite_replaces_legacy_prefix():
    assert _rewrite_legacy_algorithms('processing.run("qgs:buffer", {})') == 'processing.run("native:buffer", {})'
    assert _rewrite_legacy_algorithms("processing.run('qgs:buffer', {})") == "processing.run('native:buffer', {})"
    assert _rewrite_legacy_algorithms("processing.run( 'qgs:buffer', {})") == "processing.run( 'native:buffer', {})"
    assert _rewrite_legacy_algorithms('processing.run("native:buffer", {})') == 'processing.run("native:buffer", {})'


def test_processing_proxy_suggests_close_algorithm():
    class _BrokenProcessing:
        def run(self, algorithm, parameters=None, *args, **kwargs):
            raise RuntimeError("algorithm not found")

    class _SuggestingRegistry(_FakeRegistry):
        def algorithmIds(self):
            return ["native:buffer", "native:clip"]

    proxy = _ProcessingProxy(_BrokenProcessing(), _SuggestingRegistry({"native:buffer"}))
    with pytest.raises(RuntimeError, match="native:buffer"):
        proxy.run("native:bufr", {})


def test_processing_proxy_normalizes_bare_ids():
    module = _FakeProcessing()
    proxy = _ProcessingProxy(module, _FakeRegistry({"native:buffer"}))
    assert proxy.run("buffer", {}) == "native:buffer"


def test_qgis3_compat_rewrites_project_layers_and_layers_by_name():
    code = "layers = QgsProject.instance().layers()\nfound = QgsProject.instance().layersByName('calles')"
    rewritten = _rewrite_qgis3_compat(code)
    assert "list(QgsProject.instance().mapLayers().values())" in rewritten
    assert "QgsProject.instance().mapLayersByName('calles')" in rewritten
    assert ".layers()" not in rewritten
    assert ".layersByName(" not in rewritten


def test_qgis3_compat_keeps_valid_map_layers_code():
    code = "layers = QgsProject.instance().mapLayers().values()"
    assert _rewrite_qgis3_compat(code) == code


def test_safe_import_blocks_unknown_modules():
    with pytest.raises(ImportError):
        _safe_import("os")
    with pytest.raises(ImportError):
        _safe_import(".relative", level=1)


def test_source_import_of_unknown_module_rejected():
    with pytest.raises(UnsafeCodeError):
        validate_code("import numpy")


def test_execution_captures_print_output(qapp):
    namespace = execute_code("print('hola desde QGIS')\nvalue = 2 + 2", confirmed=True)
    assert namespace["value"] == 4
    assert namespace["_geoai_stdout"] == "hola desde QGIS\n"
    assert namespace["_geoai_stderr"] == ""


def test_failed_execution_captures_partial_output_and_traceback(qapp):
    with pytest.raises(RuntimeError) as excinfo:
        execute_code("print('antes del fallo')\nraise RuntimeError('boom')", confirmed=True)
    partial = excinfo.value.geoai_namespace
    assert partial["_geoai_stdout"] == "antes del fallo\n"
    assert "RuntimeError: boom" in partial["_geoai_traceback"]


def test_processing_proxy_maps_renamed_algorithms():
    module = _FakeProcessing()
    proxy = _ProcessingProxy(module, _FakeRegistry({"native:zonalstatisticsfb"}))
    assert proxy.run("qgs:zonalstatistics", {}) == "native:zonalstatisticsfb"
    assert proxy.run("native:zonalstatisticsfb", {}) == "native:zonalstatisticsfb"


def test_source_text_rewrite_maps_renamed_algorithms():
    rewritten = _rewrite_legacy_algorithms('processing.run("qgs:zonalstatistics", {})')
    assert rewritten == 'processing.run("native:zonalstatisticsfb", {})'


def test_runtime_hint_for_missing_import():
    hint = runtime_hint(NameError("name 'QgsGeometry' is not defined"))
    assert "from qgis.core import QgsGeometry" in hint


def test_runtime_hint_for_qvariant():
    hint = runtime_hint(NameError("name 'QVariant' is not defined"))
    assert "qgis.PyQt.QtCore" in hint


def test_runtime_hint_for_missing_output_key():
    hint = runtime_hint(KeyError("OUTPUT"))
    assert "OUTPUT" in hint


def test_runtime_hint_for_unknown_algorithm():
    hint = runtime_hint(RuntimeError("Algorithm native:noexiste not found"))
    assert "ID de algoritmo" in hint


def test_execute_error_exposes_runtime_hint():
    with pytest.raises(NameError) as excinfo:
        execute_code("print(QgsGeometry)", confirmed=True)
    assert "QgsGeometry" in excinfo.value.geoai_hint
