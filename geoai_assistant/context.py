"""Read-only QGIS project context collection.

The model needs to know *which* project it is working on, not only its CRS.
This module gathers the project title/file, active layer, layer fields and
selection counts so answers can name real layers and fields. Everything is
best-effort: a missing method or an unavailable QGIS never breaks the dock.
"""

from pathlib import Path

from .qgis_catalog import algorithm_ids, providers, qgis_version, select_algorithm_ids

MAX_FIELDS = 24


def _call(value, *args):
    """Call a Qt getter when it exists and return ``None`` on any failure."""
    if not callable(value):
        return value
    try:
        return value(*args)
    except Exception:
        return None


def _text(value):
    return value if isinstance(value, str) and value.strip() else None


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _project_title(project, file_name):
    title = _text(_call(getattr(project, "title", None)))
    if title:
        return title
    if file_name:
        return Path(file_name).stem
    return None


def _project_metadata(project):
    metadata = _call(getattr(project, "metadata", None))
    if metadata is None:
        return None, None
    title = _text(_call(getattr(metadata, "title", None)))
    abstract = _text(_call(getattr(metadata, "abstract", None)))
    if abstract and len(abstract) > 300:
        abstract = abstract[:297].rstrip() + "…"
    return title, abstract


def _layer_fields(layer):
    try:
        fields = list(layer.fields())
    except Exception:
        return []
    names = []
    for field in fields[:MAX_FIELDS]:
        name = _text(_call(getattr(field, "name", None)))
        type_name = _text(_call(getattr(field, "typeName", None)))
        if not type_name:
            type_name = _text(_call(getattr(field, "type", None)))
        if name:
            names.append(name + (":" + type_name if type_name else ""))
    return names


def _canvas_info(iface):
    if iface is None:
        return None, None
    canvas = _call(getattr(iface, "mapCanvas", None))
    if canvas is None:
        return None, None
    extent = _call(getattr(canvas, "extent", None))
    extent_text = _text(_call(getattr(extent, "toString", None))) if extent is not None else None
    scale = _number(_call(getattr(canvas, "scale", None)))
    return extent_text, scale


def collect_context(iface=None, project=None, instruction=""):
    if project is None:
        from qgis.core import QgsProject

        project = QgsProject.instance()
    file_name = _text(_call(getattr(project, "fileName", None)))
    metadata_title, metadata_abstract = _project_metadata(project)
    active = iface.activeLayer() if iface is not None else None
    active_name = _text(_call(getattr(active, "name", None))) if active is not None else None
    canvas_extent, canvas_scale = _canvas_info(iface)
    layers = []
    for layer in project.mapLayers().values():
        name = _text(_call(getattr(layer, "name", None)))
        layers.append(
            {
                "name": name,
                "id": _text(_call(getattr(layer, "id", None))),
                "type": str(_call(getattr(layer, "type", None)) or ""),
                "provider": _text(_call(getattr(layer, "providerType", None))),
                "crs": _text(_call(getattr(_call(getattr(layer, "crs", None)), "authid", None))),
                "features": _number(_call(getattr(layer, "featureCount", None))),
                "selected": _number(_call(getattr(layer, "selectedFeatureCount", None))),
                "geometry": _geometry_name(layer),
                "fields": _layer_fields(layer),
                "visible": bool(_call(getattr(layer, "isVisible", None))),
                "active": name == active_name,
            }
        )
    ids = algorithm_ids()
    return {
        "project_title": _project_title(project, file_name) or metadata_title,
        "project_file": Path(file_name).name if file_name else None,
        "project_abstract": metadata_abstract,
        "crs": _text(_call(getattr(_call(getattr(project, "crs", None)), "authid", None))),
        "crs_description": _text(_call(getattr(_call(getattr(project, "crs", None)), "description", None))),
        "active_layer": active_name,
        "layers": layers,
        "canvas_extent": canvas_extent,
        "canvas_scale": canvas_scale,
        "qgis_version": qgis_version(),
        "providers": providers(),
        "algorithms": select_algorithm_ids(instruction, ids=ids) if ids else [],
    }


def _geometry_name(layer):
    try:
        return {0: "punto", 1: "línea", 2: "polígono", 3: "ninguna"}.get(int(layer.geometryType()), None)
    except Exception:
        return None


def format_context(context):
    lines = []
    title = context.get("project_title")
    file_name = context.get("project_file")
    if title or file_name:
        label = " — ".join(part for part in (title, file_name) if part)
        lines.append("Proyecto: " + label)
    if context.get("project_abstract"):
        lines.append("Resumen del proyecto: " + str(context["project_abstract"]))
    crs = str(context.get("crs"))
    if context.get("crs_description"):
        crs += " (" + str(context["crs_description"]) + ")"
    lines.append("CRS del proyecto: " + crs)
    lines.append("Capa activa: " + str(context.get("active_layer")))
    if context.get("canvas_extent"):
        lines.append("Extensión visible del mapa: " + str(context["canvas_extent"]))
    if context.get("canvas_scale"):
        lines.append("Escala aproximada del mapa: 1:" + str(int(context["canvas_scale"])))
    if context.get("qgis_version"):
        lines.append("Versión de QGIS: " + str(context["qgis_version"]))
    if context.get("providers"):
        lines.append("Proveedores de processing instalados: " + ", ".join(context["providers"]))
    for layer in context.get("layers", []):
        marker = " ← ACTIVA" if layer.get("name") == context.get("active_layer") else ""
        line = (
            "- {name}{marker} | tipo={type} | geometría={geometry} | CRS={crs} | features={features} "
            "| selección={selected}".format(
                name=layer.get("name"),
                marker=marker,
                type=layer.get("type"),
                geometry=layer.get("geometry"),
                crs=layer.get("crs"),
                features=layer.get("features"),
                selected=layer.get("selected"),
            )
        )
        if layer.get("id"):
            line += " | id=" + str(layer["id"])
        if layer.get("provider"):
            line += " | proveedor=" + str(layer["provider"])
        if layer.get("fields"):
            line += " | campos=" + ", ".join(layer["fields"])
        lines.append(line)
    if context.get("algorithms"):
        lines.append(
            "IDs de algoritmo verificados en esta instalación (usa SOLO estos, nunca inventes): "
            + ", ".join(context["algorithms"])
        )
    return "\n".join(lines)
