"""Safe compatibility rewrites applied to generated PyQGIS before review/run.

Models frequently emit version-specific mistakes that can be fixed without
changing the intent of the snippet:

* legacy ``qgs:`` algorithm prefixes (rewritten to ``native:``);
* QGIS 2 / invented project methods (``layers()``, ``layersByName()``);
* ``QgsFields.name(index)`` instead of ``QgsFields.at(index).name()``.

Everything here is deterministic, runs before AST validation/execution and
never imports or executes the snippet. When there is nothing to rewrite the
input string is returned untouched, preserving comments and formatting.
"""

import ast
import re

# Legacy algorithm suffixes that were renamed across QGIS 3 versions.
LEGACY_ALGORITHM_ALIASES = {
    "zonalstatistics": "zonalstatisticsfb",
}

_LEGACY_ALGORITHM_RE = re.compile(r"([\"'])(qgs:|qgis:)([A-Za-z0-9_:-]+)")
_QGIS3_LAYERS_RE = re.compile(r"QgsProject\s*\.\s*instance\s*\(\s*\)\s*\.\s*layers\s*\(\s*\)")
_QGIS3_LAYERS_BY_NAME_RE = re.compile(r"(QgsProject\s*\.\s*instance\s*\(\s*\)\s*\.\s*)layersByName\s*\(")


def _rewrite_legacy_match(match):
    suffix = match.group(3)
    suffix = LEGACY_ALGORITHM_ALIASES.get(suffix.lower(), suffix)
    return match.group(1) + "native:" + suffix


def rewrite_legacy_algorithms(code):
    """Rewrite legacy `qgs:`/`qgis:` prefixes to `native:` in the source text.

    Also maps well-known renamed algorithm suffixes (e.g. zonalstatistics →
    zonalstatisticsfb) so the snippet works across QGIS 3 versions.
    """
    return _LEGACY_ALGORITHM_RE.sub(_rewrite_legacy_match, code)


def rewrite_qgis3_compat(code):
    """Rewrite common QGIS 2 / hallucinated project APIs to valid QGIS 3 code."""
    code = _QGIS3_LAYERS_RE.sub("list(QgsProject.instance().mapLayers().values())", code)
    code = _QGIS3_LAYERS_BY_NAME_RE.sub(r"\1mapLayersByName(", code)
    return code


def _is_qgsfields_source(node):
    """True for expressions that produce a ``QgsFields`` instance."""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute) and func.attr == "fields" and not node.args and not node.keywords:
        return True
    return isinstance(func, ast.Name) and func.id == "QgsFields"


def _qgsfields_names(tree):
    """Names in ``tree`` that hold a ``QgsFields`` (including simple aliases)."""
    names = set()
    assignments = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            assignments.append((node.value, node.targets))
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            assignments.append((node.value, [node.target]))
    changed = True
    while changed:
        changed = False
        for value, targets in assignments:
            holds_fields = _is_qgsfields_source(value) or (isinstance(value, ast.Name) and value.id in names)
            if not holds_fields:
                continue
            for target in targets:
                if isinstance(target, ast.Name) and target.id not in names:
                    names.add(target.id)
                    changed = True
    return names


def _is_fields_expression(node, names):
    return _is_qgsfields_source(node) or (isinstance(node, ast.Name) and node.id in names)


class _QgsFieldsCompat(ast.NodeTransformer):
    """Turn ``fields.name(i)`` into ``fields.at(i).name()`` and ``name()`` into ``names()``."""

    def __init__(self, names):
        self.names = names
        self.changed = False

    def visit_Call(self, node):
        node = self.generic_visit(node)
        if not (isinstance(node.func, ast.Attribute) and node.func.attr == "name"):
            return node
        target = node.func.value
        if not _is_fields_expression(target, self.names):
            return node
        self.changed = True
        if not node.args and not node.keywords:
            replacement = ast.Call(
                func=ast.Attribute(value=target, attr="names", ctx=ast.Load()),
                args=[],
                keywords=[],
            )
            return ast.copy_location(replacement, node)
        at_call = ast.Call(
            func=ast.Attribute(value=target, attr="at", ctx=ast.Load()),
            args=node.args,
            keywords=node.keywords,
        )
        name_call = ast.Call(
            func=ast.Attribute(value=at_call, attr="name", ctx=ast.Load()),
            args=[],
            keywords=[],
        )
        ast.copy_location(at_call, node)
        return ast.copy_location(name_call, node)


def rewrite_qgsfields(code):
    """Fix the invalid ``QgsFields.name(...)`` API used by some generated snippets.

    ``QgsFields`` has no ``name()`` method: the field object comes from
    ``fields.at(i)`` / ``fields.field(i)`` and its name is ``.name()``, while
    ``fields.names()`` returns every field name. The rewrite preserves the
    original source unless one of those calls actually needs fixing.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code
    transformer = _QgsFieldsCompat(_qgsfields_names(tree))
    new_tree = transformer.visit(tree)
    if not transformer.changed:
        return code
    ast.fix_missing_locations(new_tree)
    return ast.unparse(new_tree)


def qgsfields_misuse(code):
    """Locate ``QgsFields.name(...)`` calls: returns ``[(lineno, has_arguments)]``."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    names = _qgsfields_names(tree)
    found = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "name"):
            continue
        if _is_fields_expression(node.func.value, names):
            found.append((node.lineno, bool(node.args or node.keywords)))
    return found


def normalize_generated_code(code):
    """Apply every deterministic compatibility rewrite to a snippet."""
    code = rewrite_legacy_algorithms(code)
    code = rewrite_qgis3_compat(code)
    code = rewrite_qgsfields(code)
    return code
