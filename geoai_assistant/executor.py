"""Human-confirmed, AST-validated execution of generated PyQGIS code."""

import ast
import builtins
import contextlib
import difflib
import io
import logging
import re
import traceback
from pathlib import Path

from .qgis_compat import LEGACY_ALGORITHM_ALIASES, normalize_generated_code
from .qgis_compat import rewrite_legacy_algorithms as _rewrite_legacy_algorithms  # noqa: F401 - re-export for tests/tools
from .qgis_compat import rewrite_qgis3_compat as _rewrite_qgis3_compat  # noqa: F401 - re-export for tests/tools
from .qgis_preflight import preflight

# PyQt classes often imported by mistake from `qgis.core` in generated snippets.
QGIS_CORE_COMPAT_NAMES = ("QVariant", "QDate", "QDateTime", "QTime", "QUrl", "QPointF", "QSizeF")

ALLOWED_MODULES = {
    "qgis",
    "qgis.core",
    "qgis.gui",
    "qgis.processing",
    "qgis.PyQt",
    "processing",
    "math",
    "datetime",
    "json",
    "statistics",
    "collections",
}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "open", "__import__", "input", "breakpoint"}
# Only truly dangerous OS-level calls are blocked. `.remove` was removed from
# this list because ordinary list code (`items.remove(x)`) is common in valid
# PyQGIS snippets and `os`/`shutil` can never be imported anyway.
FORBIDDEN_ATTRIBUTES = {"system", "popen", "spawn", "spawnl", "spawnv", "rmtree"}
INJECTED_QGIS_CLASSES = (
    "QgsVectorLayer",
    "QgsRasterLayer",
    "QgsFeature",
    "QgsGeometry",
    "QgsPointXY",
    "QgsField",
    "QgsFields",
    "QgsCoordinateReferenceSystem",
    "QgsCoordinateTransform",
    "QgsDistanceArea",
    "QgsWkbTypes",
    "QgsMapLayer",
    "QgsVectorFileWriter",
    "QgsRectangle",
    "QgsUnitTypes",
    "QgsPoint",
    "QgsSpatialIndex",
    "QgsMessageLog",
    "Qgis",
    "QgsProcessingContext",
    "QgsProcessingFeedback",
    "QgsFeatureRequest",
    "QgsExpression",
    "QgsLineString",
    "QgsPolygon",
    "QgsMultiPoint",
    "QColor",
    "QFont",
)
SAFE_BUILTINS = {
    name: getattr(builtins, name)
    for name in (
        "abs",
        "all",
        "any",
        "ascii",
        "bin",
        "bool",
        "bytearray",
        "bytes",
        "callable",
        "chr",
        "complex",
        "delattr",
        "dict",
        "divmod",
        "enumerate",
        "filter",
        "float",
        "format",
        "frozenset",
        "getattr",
        "hasattr",
        "hash",
        "hex",
        "id",
        "int",
        "isinstance",
        "issubclass",
        "iter",
        "len",
        "list",
        "map",
        "max",
        "min",
        "next",
        "object",
        "oct",
        "ord",
        "pow",
        "print",
        "range",
        "repr",
        "reversed",
        "round",
        "set",
        "slice",
        "sorted",
        "str",
        "sum",
        "super",
        "tuple",
        "type",
        "zip",
        "BaseException",
        "Exception",
        "ValueError",
        "TypeError",
        "RuntimeError",
        "ImportError",
        "AttributeError",
        "KeyError",
        "IndexError",
        "ZeroDivisionError",
        "ArithmeticError",
        "LookupError",
        "NameError",
        "OSError",
        "FileNotFoundError",
        "NotImplementedError",
        "StopIteration",
        "OverflowError",
        "MemoryError",
        "UnicodeDecodeError",
        "UnicodeEncodeError",
        "Warning",
        "UserWarning",
        "True",
        "False",
        "None",
    )
    if hasattr(builtins, name)
}


class UnsafeCodeError(ValueError):
    pass


def _module_root(name):
    """First segment of a dotted module name (`qgis.core` -> `qgis`).

    Any `qgis.*` submodule (qgis.utils, qgis.PyQt.QtCore, ...) is trusted, so
    the check reduces to the first segment being in the allow list.
    """
    return name.split(".")[0]


def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    """Minimal import hook so `import` statements work inside exec().

    Only validated modules can be imported; source-level `__import__` calls are
    still rejected by the AST validator.
    """
    if level:
        raise ImportError("Importaciones relativas no permitidas.")
    root = _module_root(name)
    if name not in ALLOWED_MODULES and root not in ALLOWED_MODULES:
        raise ImportError("Módulo no permitido: " + name)
    return builtins.__import__(name, globals, locals, fromlist, level)


SAFE_BUILTINS["__import__"] = _safe_import


def validate_code(code):
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise UnsafeCodeError("Código Python inválido: " + str(exc)) from exc
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in ALLOWED_MODULES and _module_root(alias.name) not in ALLOWED_MODULES:
                    raise UnsafeCodeError("Módulo no permitido: " + alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module not in ALLOWED_MODULES and _module_root(module) not in ALLOWED_MODULES:
                raise UnsafeCodeError("Módulo no permitido: " + module)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in FORBIDDEN_CALLS:
                raise UnsafeCodeError("Función no permitida: " + node.func.id)
        elif isinstance(node, ast.Attribute) and (node.attr in FORBIDDEN_ATTRIBUTES or node.attr.startswith("__")):
            raise UnsafeCodeError("Operación no permitida: " + node.attr)
        elif isinstance(node, ast.Name) and node.id.startswith("__"):
            raise UnsafeCodeError("Acceso a nombres internos no permitido.")
        elif isinstance(node, (ast.Global, ast.Nonlocal, ast.AsyncFunctionDef, ast.Await, ast.Yield, ast.YieldFrom)):
            raise UnsafeCodeError("Construcción Python no permitida: " + type(node).__name__)
    return tree


def runtime_hint(exc, code=""):
    """Return an actionable, version-aware hint for a runtime exception.

    The hint is fed back to the model together with the real traceback so the
    retry fixes the true cause (missing import, renamed API across QGIS
    versions, unknown algorithm id, missing OUTPUT key…).
    """
    message = str(exc or "")
    name = type(exc).__name__
    if name == "NameError":
        match = re.search(r"name '([^']+)' is not defined", message)
        if match:
            symbol = match.group(1)
            if symbol == "QVariant":
                return "QVariant no está importado; agrega `from qgis.PyQt.QtCore import QVariant` (no existe en qgis.core)"
            if symbol.startswith("Qgs") or symbol in ("Qgis", "QgsProject", "QgsGeometry", "QgsFeature", "QgsField"):
                return f"falta importar {symbol}; agrega `from qgis.core import {symbol}`"
            if symbol.lower() == "processing":
                return "processing no está definido; agrega `from qgis import processing`"
            return f"el nombre '{symbol}' no está definido; decláralo o importa su módulo permitido"
    if name == "AttributeError":
        match = re.search(r"'([^']+)' object has no attribute '([^']+)'", message)
        if match:
            return (
                f"la API de tu QGIS no tiene {match.group(1)}.{match.group(2)}; "
                "puede haber cambiado entre versiones. Usa la alternativa estable o `processing.run` "
                "con un ID verificado del contexto"
            )
        return "método o atributo inexistente en tu versión de QGIS; usa solo métodos compatibles documentados"
    if name == "TypeError":
        return (
            "la firma de la función o método no coincide con tu versión de QGIS; "
            "revisa los parámetros documentados y no pases argumentos de versiones antiguas"
        )
    if name == "KeyError":
        return f"falta la clave {message} en el resultado de processing; revisa `resultado['OUTPUT']`"
    lowered = message.lower()
    if "algorithm" in lowered or "no existe en tu qgis" in lowered:
        return "el ID de algoritmo no existe en esta instalación; usa solo IDs de la lista verificada del contexto"
    if name == "ImportError":
        return "la importación no existe en tu QGIS; importa solo clases de las reglas del prompt o usa processing.run"
    return ""


def get_logger():
    logger = logging.getLogger("geoai_assistant")
    if not logger.handlers:
        log_dir = Path.home() / ".qgis"
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_dir / "geoai_assistant.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


class _ProcessingProxy:
    """Accept the legacy `qgs:` prefix used by some generated snippets.

    QGIS exposes the same algorithms as `native:` (for example
    `native:buffer`). Models sometimes emit `qgs:buffer`, which does not exist
    and raises `algorithm not found`. The proxy only rewrites the prefix when
    the `qgs:` algorithm is missing and the `native:` one exists.
    """

    def __init__(self, module, registry):
        self._module = module
        self._registry = registry

    def run(self, algorithm, parameters=None, *args, **kwargs):
        if isinstance(algorithm, str):
            algorithm = self._normalize_id(algorithm)
        try:
            return self._module.run(algorithm, parameters, *args, **kwargs)
        except Exception as exc:
            raise self._friendly_error(algorithm, exc) from exc

    def _normalize_id(self, algorithm):
        """Map `qgs:`/`qgis:` and bare ids to the `native:` provider when valid."""
        if self._registry.algorithmById(algorithm) is not None:
            return algorithm
        suffix = algorithm.split(":", 1)[1] if ":" in algorithm else algorithm
        suffix = LEGACY_ALGORITHM_ALIASES.get(suffix.lower(), suffix)
        candidate = "native:" + suffix
        if self._registry.algorithmById(candidate) is not None:
            return candidate
        return algorithm

    def _friendly_error(self, algorithm, exc):
        if self._registry.algorithmById(algorithm) is not None:
            return exc
        try:
            known = list(self._registry.algorithmIds())
        except Exception:
            known = []
        suggestion = difflib.get_close_matches(algorithm, known, n=3, cutoff=0.5)
        text = f"El algoritmo '{algorithm}' no existe en tu QGIS."
        if suggestion:
            text += " ¿Quisiste decir: " + ", ".join(suggestion) + "?"
        return RuntimeError(text)

    def __getattr__(self, name):
        return getattr(self._module, name)


def _processing_namespace(processing):
    if processing is None:
        return None
    try:
        from qgis.core import QgsApplication
    except Exception:
        return processing
    registry = QgsApplication.processingRegistry()
    if registry is None:
        return processing
    return _ProcessingProxy(processing, registry)


def _ensure_qgis_core_compat(qgis_core):
    """Expose PyQt types that models often import from `qgis.core` by mistake.

    For example `from qgis.core import QVariant` fails because QVariant lives in
    `qgis.PyQt.QtCore`. Adding the missing names to the module at runtime keeps
    generated snippets working without touching QGIS itself.
    """
    try:
        from qgis.PyQt import QtCore
    except Exception:
        return
    for name in QGIS_CORE_COMPAT_NAMES:
        if not hasattr(qgis_core, name) and hasattr(QtCore, name):
            try:
                setattr(qgis_core, name, getattr(QtCore, name))
            except Exception:
                pass


def dry_run(code):
    """Validate generated code without executing anything.

    Applies the same compatibility rewrites and AST validation as `execute_code`
    and compiles the tree so syntax errors surface, then returns a small report.
    No QGIS layer, file or project is touched.
    """
    code = normalize_generated_code(code)
    tree = validate_code(code)
    compile(tree, "<geoai-dry-run>", "exec")
    return {
        "code": code,
        "statements": len(tree.body),
        "lines": code.count("\n") + 1,
        "issues": preflight(code),
    }


def created_layer_ids(namespace):
    """Return the ids of layers created by the last `execute_code` call."""
    return list(namespace.get("_geoai_created_layers", []))


def undo_layers(layer_ids):
    """Remove layers created by a previous run and return how many were removed."""
    from qgis.core import QgsProject

    project = QgsProject.instance()
    removed = 0
    for layer_id in layer_ids or []:
        if project.mapLayer(layer_id) is not None:
            project.removeMapLayer(layer_id)
            removed += 1
    return removed


def execute_code(code, iface=None, confirmed=False):
    if not confirmed:
        raise UnsafeCodeError("La ejecución requiere confirmación explícita.")
    code = normalize_generated_code(code)
    tree = validate_code(code)
    from qgis import core as qgis_core
    from qgis.core import QgsProject

    _ensure_qgis_core_compat(qgis_core)
    try:
        before = {layer.id() for layer in QgsProject.instance().mapLayers().values()}
    except Exception:
        before = set()
    namespace = {"__builtins__": SAFE_BUILTINS, "iface": iface, "QgsProject": QgsProject}
    # Generated snippets often forget imports; expose the common classes too.
    for class_name in INJECTED_QGIS_CLASSES:
        class_object = getattr(qgis_core, class_name, None)
        if class_object is not None:
            namespace[class_name] = class_object
    # The QGIS console preloads `processing`; generated code often relies on it
    # without an explicit import. Inject it only when it is actually available.
    try:
        import processing
    except ImportError:
        try:
            from qgis import processing
        except ImportError:
            processing = None
    if processing is not None:
        namespace["processing"] = _processing_namespace(processing)
    try:
        import qgis
    except ImportError:
        pass
    else:
        namespace["qgis"] = qgis

    stdout = io.StringIO()
    stderr = io.StringIO()
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exec(compile(tree, "<geoai-assistant>", "exec"), namespace, namespace)
    except Exception as exc:
        get_logger().exception("Generated code execution failed")
        # Keep whatever the failed run already created in the project so the
        # Undo button can still clean it up.
        try:
            after = {layer.id() for layer in QgsProject.instance().mapLayers().values()}
        except Exception:
            after = set()
        partial = dict(namespace)
        partial["_geoai_created_layers"] = list(after - before)
        partial["_geoai_stdout"] = stdout.getvalue()
        partial["_geoai_stderr"] = stderr.getvalue()
        partial["_geoai_traceback"] = traceback.format_exc()
        partial["_geoai_hint"] = runtime_hint(exc, code)
        exc.geoai_namespace = partial
        exc.geoai_hint = partial["_geoai_hint"]
        raise
    try:
        after = {layer.id() for layer in QgsProject.instance().mapLayers().values()}
    except Exception:
        after = before
    namespace["_geoai_created_layers"] = list(after - before)
    namespace["_geoai_stdout"] = stdout.getvalue()
    namespace["_geoai_stderr"] = stderr.getvalue()
    get_logger().info("Generated code executed after explicit confirmation (v0.7.3)")
    return namespace


get_logger().info("AXOLOTE GeoAI Assistant v0.7.3 executor loaded")
