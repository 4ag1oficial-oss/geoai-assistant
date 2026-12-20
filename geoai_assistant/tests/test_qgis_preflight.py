import pytest

from geoai_assistant.qgis_preflight import has_blocking_issues, preflight


class FakeParam:
    def __init__(self, name, required=False):
        self._name = name
        self._required = required

    def name(self):
        return self._name

    def flags(self):
        return 1 if self._required else 0


class FakeAlgorithm:
    def __init__(self, params=()):
        self._params = list(params)

    def parameterDefinitions(self):
        return self._params


class FakeRegistry:
    def __init__(self, algorithms):
        self._algorithms = algorithms

    def algorithmById(self, algorithm):
        return self._algorithms.get(algorithm)

    def algorithmIds(self):
        return list(self._algorithms)


def test_syntax_error_is_reported():
    issues = preflight("def broken(:", ids=set())
    assert has_blocking_issues(issues)


def test_without_qgis_only_syntax_runs():
    assert preflight("print(1)", ids=None) == []


def test_unknown_class_is_error_with_suggestion():
    # The conftest stub of qgis.core only defines QgsProject.
    issues = preflight("from qgis.core import QgsVectorLayer", ids={"native:buffer"})
    assert has_blocking_issues(issues)
    assert any("QgsVectorLayer" in issue["message"] for issue in issues)


def test_known_class_passes():
    assert preflight("from qgis.core import QgsProject", ids={"native:buffer"}) == []


def test_unknown_algorithm_is_error():
    registry = FakeRegistry({"native:buffer": FakeAlgorithm()})
    issues = preflight(
        'processing.run("native:bufr", {})',
        ids={"native:buffer"},
        registry_obj=registry,
    )
    assert has_blocking_issues(issues)
    assert any("native:bufr" in issue["message"] for issue in issues)


def test_legacy_prefix_is_normalized():
    registry = FakeRegistry({"native:buffer": FakeAlgorithm([FakeParam("INPUT", True)])})
    issues = preflight(
        'processing.run("qgs:buffer", {"INPUT": layer})',
        ids={"native:buffer"},
        registry_obj=registry,
    )
    assert issues == []


def test_unknown_parameter_and_missing_required_are_errors():
    registry = FakeRegistry({"native:buffer": FakeAlgorithm([FakeParam("INPUT", True), FakeParam("DISTANCE")])})
    issues = preflight(
        'processing.run("native:buffer", {"DIST": 5})',
        ids={"native:buffer"},
        registry_obj=registry,
    )
    messages = [issue["message"] for issue in issues]
    assert any("DIST" in message for message in messages)
    assert any("INPUT" in message for message in messages)


def test_missing_method_is_warning():
    issues = preflight(
        "from qgis.core import QgsProject\nproject = QgsProject.instance()\nproject.foo()",
        ids={"native:buffer"},
    )
    assert not has_blocking_issues(issues)
    assert any("foo" in issue["message"] and issue["level"] == "warning" for issue in issues)


@pytest.mark.parametrize(
    "code",
    ["print(1)", "from qgis.core import QgsProject\nx = 1"],
)
def test_clean_code_has_no_issues(code):
    assert preflight(code, ids=set()) == []


def test_qgsfields_name_is_blocking_error_with_suggestion():
    issues = preflight("fields = layer.fields()\nname = fields.name(0)", ids=set())
    assert has_blocking_issues(issues)
    target = [issue for issue in issues if "QgsFields" in issue["message"]]
    assert target and target[0]["line"] == 2
    assert target[0]["suggestion"] == "fields.at(i).name()"


def test_qgsfields_name_without_arguments_suggests_names():
    issues = preflight("fields = layer.fields()\nnames = fields.name()", ids=set())
    target = [issue for issue in issues if "QgsFields" in issue["message"]]
    assert target and target[0]["suggestion"] == "fields.names()"


def test_valid_qgsfields_usage_has_no_issues():
    code = "fields = layer.fields()\nfor field in fields:\n    print(field.name())\nprint(fields.at(0).name())"
    assert preflight(code, ids=set()) == []
