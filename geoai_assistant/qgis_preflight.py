"""Check generated snippets against the real QGIS installation before showing them.

The checks are advisory-by-design: they only flag things that provably do not
exist (missing classes, unknown algorithm ids, unknown or missing processing
parameters, suspicious methods). When QGIS is unavailable everything except
the syntax check is skipped, so tests and headless tools keep working.
"""

import ast
import difflib
import importlib

from .qgis_catalog import algorithm_ids, registry
from .qgis_compat import qgsfields_misuse

QGIS_MODULES = ("qgis.core", "qgis.gui")


def _suggestions(name, candidates, count=3):
    return difflib.get_close_matches(name, candidates, n=count, cutoff=0.5)


def _normalize_id(algorithm):
    for prefix in ("qgs:", "qgis:"):
        if algorithm.startswith(prefix):
            return "native:" + algorithm[len(prefix) :]
    return algorithm


def preflight(code, ids=None, registry_obj=None):
    """Return a list of issues ``{level, line, message, suggestion}``.

    ``level`` is ``error`` when the run would certainly fail and ``warning``
    when something looks off but might be valid.
    """
    issues = []
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [{"level": "error", "line": getattr(exc, "lineno", 1) or 1, "message": "SyntaxError: " + str(exc)}]

    for line, has_args in qgsfields_misuse(code):
        issues.append(
            {
                "level": "error",
                "line": line,
                "message": (
                    "QgsFields no tiene .name(); para un campo por índice usa fields.at(i).name() "
                    "y para la lista completa fields.names()"
                ),
                "suggestion": "fields.at(i).name()" if has_args else "fields.names()",
            }
        )

    if ids is None:
        ids = algorithm_ids()
    if registry_obj is None and ids is not None:
        registry_obj = registry()
    qgis_available = ids is not None

    classes = {}
    if qgis_available:
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module in QGIS_MODULES:
                try:
                    module = importlib.import_module(node.module)
                except Exception:
                    continue
                for alias in node.names:
                    if not hasattr(module, alias.name):
                        suggestion = _suggestions(alias.name, dir(module))
                        issues.append(
                            {
                                "level": "error",
                                "line": node.lineno,
                                "message": f"{node.module}.{alias.name} no existe en tu QGIS",
                                "suggestion": suggestion[0] if suggestion else None,
                            }
                        )
                    else:
                        classes[alias.asname or alias.name] = getattr(module, alias.name)

    # Track variables assigned from a known class so instance methods can be
    # checked too (e.g. `project = QgsProject.instance()`).
    typed = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
            continue
        call = node.value
        target_class = None
        if isinstance(call.func, ast.Name):
            target_class = classes.get(call.func.id)
        elif (
            isinstance(call.func, ast.Attribute)
            and call.func.attr == "instance"
            and isinstance(call.func.value, ast.Name)
        ):
            target_class = classes.get(call.func.value.id)
        if target_class is not None:
            for target in node.targets:
                if isinstance(target, ast.Name):
                    typed[target.id] = target_class

    if qgis_available:
        for node in ast.walk(tree):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "run"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "processing"
            ):
                continue
            if not node.args or not isinstance(node.args[0], ast.Constant) or not isinstance(node.args[0].value, str):
                continue
            algorithm = _normalize_id(node.args[0].value)
            if registry_obj is None:
                continue
            algorithm_obj = registry_obj.algorithmById(algorithm)
            if algorithm_obj is None:
                suggestion = _suggestions(algorithm, list(ids))
                issues.append(
                    {
                        "level": "error",
                        "line": node.lineno,
                        "message": f"El algoritmo '{algorithm}' no existe en tu QGIS",
                        "suggestion": suggestion[0] if suggestion else None,
                    }
                )
                continue
            _check_parameters(node, algorithm_obj, algorithm, issues)

    if qgis_available:
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                continue
            if not isinstance(node.func.value, ast.Name):
                continue
            target = classes.get(node.func.value.id) or typed.get(node.func.value.id)
            if target is None:
                continue
            method = node.func.attr
            if not hasattr(target, method):
                suggestion = _suggestions(method, dir(target))
                issues.append(
                    {
                        "level": "warning",
                        "line": node.lineno,
                        "message": f"{getattr(target, '__name__', target)} no tiene el método '{method}'",
                        "suggestion": suggestion[0] if suggestion else None,
                    }
                )
    return issues


def _check_parameters(call_node, algorithm_obj, algorithm, issues):
    if len(call_node.args) < 2 or not isinstance(call_node.args[1], ast.Dict):
        return
    given = set()
    for key in call_node.args[1].keys:
        if isinstance(key, ast.Constant) and isinstance(key.value, str):
            given.add(key.value)
    try:
        definitions = algorithm_obj.parameterDefinitions()
    except Exception:
        return
    known = {}
    required = []
    try:
        from qgis.core import QgsProcessingParameterDefinition

        required_flag = QgsProcessingParameterDefinition.FlagRequired
    except Exception:
        required_flag = None
    for definition in definitions:
        name = definition.name()
        known[name] = name
        if required_flag is not None and definition.flags() & required_flag:
            required.append(name)
    for key in sorted(given):
        if key not in known:
            suggestion = _suggestions(key, list(known))
            issues.append(
                {
                    "level": "error",
                    "line": call_node.lineno,
                    "message": f"'{key}' no es un parámetro de {algorithm} (usa: {', '.join(sorted(known))})",
                    "suggestion": suggestion[0] if suggestion else None,
                }
            )
    for name in required:
        if name not in given:
            issues.append(
                {
                    "level": "error",
                    "line": call_node.lineno,
                    "message": f"Falta el parámetro obligatorio '{name}' de {algorithm}",
                    "suggestion": name,
                }
            )


def has_blocking_issues(issues):
    return any(issue["level"] == "error" for issue in issues or [])


def count_issues(issues):
    errors = sum(1 for issue in issues or [] if issue["level"] == "error")
    return errors, len(issues or []) - errors
