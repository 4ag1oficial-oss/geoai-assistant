"""Heuristic clarifying questions, kept as a fallback for the model.

The model is the one that primarily asks structured multiple-choice questions
(see ``prompts.parse_clarifications``). These deterministic heuristics only
help when the model answers with plain text for a vague request: they suggest
which layer, which field, the buffer distance or the target CRS. The function
is pure and deterministic so it is easy to test without Qt or a real LLM.
"""

import re
import unicodedata

_VAGUE_PHRASES = {
    "hazlo",
    "haz algo",
    "haz eso",
    "haz esto",
    "haz",
    "ayudame",
    "ayuda",
    "procesa",
    "procesalo",
    "procesala",
    "arregla",
    "corrige",
    "ejecuta",
    "do it",
    "do something",
    "help",
    "help me",
    "fix it",
    "fix",
    "process it",
    "run it",
    "go",
}

_OPERATION_RE = re.compile(
    r"\b(buffer|disolv\w*|disuelv\w*|dissolve|filtr\w*|filter|seleccion\w*|select\w*|reproyect\w*|reproject\w*|"
    r"interse\w*|intersect\w*|clip|recorta\w*|union|une|merge|zonal|estadistic\w*|statistic\w*|"
    r"suma\w*|sum|cuenta\w*|count|agrupa\w*|group|ordena\w*|order|area|longitud|length|distancia\w*|"
    r"distance|proximidad|nearest|crea\w*|create|agrega\w*|add|actualiza\w*|update|modifica\w*|modify|"
    r"calcula\w*|calculate|muestra\w*|show|filtra\w*)\b"
)

_FIELD_OPERATION_RE = re.compile(
    r"\b(filtra|filtrar|filtro|filter|where|expresion|selecciona|seleccionar|select|consulta|"
    r"agrupa|agrupar|agrupacion|group by|estadistica|estadisticas|statistic|statistics|suma|sumar|sum|"
    r"promedio|average|media|conteo|cuenta|count|ordena|ordenar|order by|join|une por|unir por|"
    r"disuelve por|disolver por|dissolve by)\b"
)


def _fold(text):
    value = unicodedata.normalize("NFKD", str(text or ""))
    value = "".join(char for char in value if not unicodedata.combining(char))
    return value.casefold()


def _clean(folded):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", folded)).strip()


def _layer_label(layer, active_name, language):
    name = (layer or {}).get("name") or active_name
    if name:
        return str(name)
    return "la capa activa" if language != "en" else "the active layer"


def _fields(layer):
    names = []
    for field in (layer or {}).get("fields") or []:
        base = str(field).split(":", 1)[0].strip()
        if base and base not in names:
            names.append(base)
    return names


def _mentions_field(folded, fields):
    for field in fields:
        name = _fold(field)
        if not name:
            continue
        if re.search(r"(?<![a-z0-9_])" + re.escape(name) + r"(?![a-z0-9_])", folded):
            return True
        spaced = name.replace("_", " ")
        if spaced != name and spaced in folded:
            return True
    return False


def _target_layer(folded, context):
    layers = [layer for layer in (context or {}).get("layers") or [] if isinstance(layer, dict) and layer.get("name")]
    named = None
    for layer in layers:
        name = _fold(layer["name"])
        if name and name in folded and (named is None or len(name) > len(_fold(named["name"]))):
            named = layer
    if named is not None:
        return named, layers
    active_name = (context or {}).get("active_layer")
    if active_name:
        for layer in layers:
            if layer.get("name") == active_name:
                return layer, layers
        return {"name": active_name, "fields": []}, layers
    return None, layers


def _vague_options(language):
    if language == "en":
        return [
            "Create a 500 m buffer on the active layer",
            "Dissolve the active layer",
            "Filter the layer by a field",
            "Reproject the active layer",
            "Count features by field",
        ]
    return [
        "Crear un buffer de 500 m en la capa activa",
        "Disolver la capa activa",
        "Filtrar la capa por un campo",
        "Reproyectar la capa activa",
        "Contar entidades por campo",
    ]


def _buffer_question(label, language):
    return {
        "question": f"What distance should the buffer use for «{label}»?"
        if language == "en"
        else f"¿Qué distancia quieres para el buffer de «{label}»?",
        "options": ["100 m", "500 m", "1 km", "2 km"],
    }


def _reproject_question(label, language):
    return {
        "question": f"Which CRS should «{label}» be reprojected to?"
        if language == "en"
        else f"¿A qué CRS quieres reproyectar «{label}»?",
        "options": [
            "EPSG:4326 (WGS 84)",
            "EPSG:32614 (UTM 14N)",
            "EPSG:6372 (México ITRF2008)",
        ],
    }


def _field_question(label, fields, language):
    return {
        "question": f"Which field of «{label}» do you want to use?"
        if language == "en"
        else f"¿Qué campo de «{label}» quieres usar?",
        "options": list(fields),
    }


def _layer_question(layers, language):
    return {
        "question": "Which layer do you want to work with?"
        if language == "en"
        else "¿Sobre qué capa quieres trabajar?",
        "options": [str(layer["name"]) for layer in layers],
    }


def _disolve_question(label, language):
    return {
        "question": f"Should «{label}» be dissolved by field or by all features?"
        if language == "en"
        else f"¿Debería «{label}» disolverse por campo o por todas las entidades?",
        "options": ["by field", "by all features"],
    }


def _clip_union_question(label, language):
    return {
        "question": f"What should be clipped or united with «{label}»?"
        if language == "en"
        else f"¿Qué debería recortarse o unirse con «{label}»?",
        "options": ["another layer", "a bounding box", "a polygon"],
    }


def _statistic_question(label, language):
    return {
        "question": f"What statistic should be calculated for «{label}»?"
        if language == "en"
        else f"¿Qué estadística debería calcularse para «{label}»?",
        "options": ["count", "sum", "mean", "min", "max", "range"],
    }


def _filter_question(label, language):
    return {
        "question": f"How should «{label}» be filtered?" if language == "en" else f"¿Cómo debería filtrarse «{label}»?",
        "options": ["by value", "by range", "by attribute", "by spatial query"],
    }


def _export_question(language):
    return {
        "question": "What format should the result be exported to?"
        if language == "en"
        else "¿En qué formato debería exportarse el resultado?",
        "options": ["GeoJSON", "Shapefile", "GeoPackage", "KML"],
    }


def _reproject_no_crs_question(label, language):
    return {
        "question": f"Which CRS should «{label}» be reprojected to?"
        if language == "en"
        else f"¿A qué CRS quieres reproyectar «{label}»?",
        "options": [
            "EPSG:4326 (WGS 84)",
            "EPSG:32614 (UTM 14N)",
            "EPSG:6372 (México ITRF2008)",
        ],
    }


def _buffer_no_distance_question(label, language):
    return {
        "question": f"What distance should the buffer use for «{label}»?"
        if language == "en"
        else f"¿Qué distancia quieres para el buffer de «{label}»?",
        "options": ["100 m", "500 m", "1 km", "2 km"],
    }


def is_small_talk(instruction, context=None):
    """True when the message is just a greeting, thanks or chat.

    Small talk must never call the code model: AXO answers conversationally
    without proposing code. Any QGIS operation, layer name or domain word
    makes it a real request instead.
    """
    instruction = str(instruction or "").strip()
    if not instruction:
        return False
    folded = _fold(instruction)
    if _OPERATION_RE.search(folded):
        return False
    if re.search(
        r"\b(capa|capas|layer|layers|buffer|geometr\w*|mapa|map|shape|shp|gpkg|geojson|"
        r"python|pyqgis|script|codigo|code|datos|data|archivo|file|qgis|epsg|crs|feature|"
        r"entidad|entidades|atributo|campo|field|disuelv\w*|disolv\w*|reproyect\w*|clip|"
        r"union|zonal|estadistic\w*|statistic\w*|export\w*|guardar|save|distancia\w*)\b",
        folded,
    ):
        return False
    for layer in (context or {}).get("layers") or []:
        if isinstance(layer, dict):
            name = _fold(layer.get("name") or "").strip()
            if name and name in folded:
                return False
    if len(folded.split()) > 14:
        return False
    phrases = re.compile(
        r"\b(hola|holi|buenas|buenos dias|buenas tardes|buenas noches|hey|que tal|"
        r"como estas|como te va|que haces|gracias|muchas gracias|de nada|adios|"
        r"hasta luego|nos vemos|quien eres|como te llamas|que puedes hacer|"
        r"que sabes hacer|ayuda|help|hello|hi|good morning|good afternoon|"
        r"good evening|how are you|what can you do|who are you|thanks|thank you|"
        r"bye|goodbye|que onda|que pex|como va|todo bien)\b"
    )
    return bool(phrases.search(folded))


def clarification_for(instruction, context, language="es"):
    """Return ``{"question": str, "options": [str]}`` or ``None``.

    ``context`` uses the dictionary returned by :func:`collect_context`.

    This is a convenience wrapper that returns only the first clarification
    when multiple are available. For a sequential panel with all clarifications,
    use :func:`clarifications_for`.
    """
    result = clarifications_for(instruction, context, language)
    return result[0] if result else None


def clarifications_for(instruction, context, language="es"):
    """Return a list of up to 3 clarifying questions.

    ``context`` uses the dictionary returned by :func:`collect_context`.

    Each element is a dict with keys ``question`` and ``options``.
    The list is ordered by priority (most likely missing detail first).
    Returns an empty list if no clarification is needed.
    """
    instruction = str(instruction or "").strip()
    if not instruction:
        return []
    language = "en" if language == "en" else "es"
    folded = _fold(instruction)
    cleaned = _clean(folded)
    words = cleaned.split()
    context = context if isinstance(context, dict) else {}

    looks_like_operation = bool(_OPERATION_RE.search(folded))
    if cleaned in _VAGUE_PHRASES or (len(words) <= 2 and not looks_like_operation):
        return [
            {
                "question": (
                    "What exactly do you want to do, and on which layer? Pick a common task or type your answer."
                    if language == "en"
                    else "¿Qué quieres hacer exactamente y sobre qué capa? Elige una tarea común o escribe tu respuesta."
                ),
                "options": _vague_options(language),
            }
        ]

    target, layers = _target_layer(folded, context)
    active_name = context.get("active_layer")
    label = _layer_label(target, active_name, language)

    # Multiple clarifications: layer, buffer distance, CRS, field, etc.
    clarifications = []

    # 1. Ambiguous layer
    if target is None and len(layers) > 1:
        clarifications.append(_layer_question(layers, language))

    # 2. Buffer without distance
    if re.search(r"\bbuffer\b", folded) and not re.search(r"\d", folded):
        clarifications.append(_buffer_no_distance_question(label, language))

    # 3. Reproject without CRS
    if re.search(r"\b(reproyect\w*|reproject\w*)\b", folded) and not re.search(
        r"epsg\s*:?\s*\d{4,6}|\b\d{4,6}\b", folded
    ):
        clarifications.append(_reproject_no_crs_question(label, language))

    # 4. Field operation without field mentioned
    fields = _fields(target)
    field_operation = bool(_FIELD_OPERATION_RE.search(folded)) and "zonal" not in folded
    if field_operation and fields and not _mentions_field(folded, fields):
        clarifications.append(_field_question(label, fields, language))

    # 5. Dissolve without specification
    if re.search(r"\b(dissolv\w*|disolv\w*|disuelv\w*)\b", folded) and not re.search(r"\bby\s+field\b", folded):
        clarifications.append(_disolve_question(label, language))

    # 6. Clip/union without specification
    if re.search(r"\b(clip|recorta|union|une)\b", folded) and not re.search(
        r"\b(another\s+layer|bounding\s+box|polygon)\b", folded
    ):
        clarifications.append(_clip_union_question(label, language))

    # 7. Statistics without specification
    if re.search(r"\b(zonal|estadistic\w*|statistic\w*)\b", folded) and not re.search(
        r"\b(count|sum|mean|min|max|range)\b", folded
    ):
        clarifications.append(_statistic_question(label, language))

    # 8. Filter without specification
    field_operation = bool(_FIELD_OPERATION_RE.search(folded)) and "zonal" not in folded
    if field_operation and not _mentions_field(folded, fields):
        clarifications.append(_filter_question(label, language))

    # 9. Export without format
    if re.search(r"\b(exportar|export|guardar|save)\b", folded) and not re.search(
        r"\b(geojson|shapefile|geopackage|kml)\b", folded
    ):
        clarifications.append(_export_question(language))

    # Return at most 3 clarifications
    return clarifications[:3]
