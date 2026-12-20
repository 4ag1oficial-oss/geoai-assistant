"""Compatibility, version and packaging invariants for QGIS 3.28-3.40 / Qt5-Qt6."""

import ast
import py_compile
import re
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
PROJECT = PKG.parent


def production_files():
    return [path for path in PKG.rglob("*.py") if "tests" not in path.parts and "__pycache__" not in path.parts]


def test_production_code_never_imports_pyqt_directly():
    offenders = []
    for path in production_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            for module in modules:
                if module.split(".")[0] in {"PyQt5", "PyQt6", "PySide2", "PySide6"}:
                    offenders.append(f"{path.name}: {module}")
    assert offenders == []


def test_all_plugin_modules_compile():
    for path in production_files():
        py_compile.compile(str(path), doraise=True)


def test_metadata_declares_qgis_and_qt_range():
    metadata = (PKG / "metadata.txt").read_text(encoding="utf-8")
    fields = dict(line.split("=", 1) for line in metadata.splitlines() if "=" in line and not line.startswith("["))
    assert fields["qgisMinimumVersion"] == "3.28"
    assert fields.get("supportsQt6") == "True"
    assert fields["version"] == version_from_metadata()


def version_from_metadata():
    for line in (PKG / "metadata.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("version="):
            return line.split("=", 1)[1].strip()
    raise AssertionError("metadata.txt has no version")


def test_versions_are_consistent_across_docs():
    version = version_from_metadata()
    pyproject = (PROJECT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^version\s*=\s*"' + re.escape(version) + '"', pyproject, re.MULTILINE)
    changelog = (PROJECT / "CHANGELOG.md").read_text(encoding="utf-8")
    first = re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.MULTILINE)
    assert first and first.group(1) == version
    for readme in ("README.md", "README.es.md"):
        text = (PROJECT / readme).read_text(encoding="utf-8")
        assert f"geoai_assistant-{version}.zip" in text, readme
