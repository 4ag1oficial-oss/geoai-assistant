"""Live catalog of the installed QGIS: version, providers and algorithm ids.

The prompt and the preflight checks use this module so the model only sees
commands that actually exist in the user's QGIS installation. When QGIS is
not available (unit tests, headless tools) everything degrades to a curated
fallback list instead of raising.
"""

import re

# Curated list of well-known algorithm ids. At runtime every id is validated
# against the real registry; ids that do not exist are dropped. This list is
# only used as-is when there is no QGIS installation to query.
FALLBACK_ALGORITHM_IDS = [
    "native:buffer",
    "native:dissolve",
    "native:merge",
    "native:union",
    "native:intersection",
    "native:difference",
    "native:clip",
    "native:splitpolygon",
    "native:fixgeometries",
    "native:multiparttosingleparts",
    "native:convexhull",
    "native:voronoipolygons",
    "native:delaunaytriangulation",
    "native:simplifygeometries",
    "native:densifygeometries",
    "native:shortestline",
    "native:fieldcalculator",
    "native:addedfieldsvalues",
    "native:refactorfields",
    "native:deletecolumn",
    "native:renamingfields",
    "native:extractspecificattributes",
    "native:selectbyexpression",
    "native:extractbyexpression",
    "native:selectbyattribute",
    "native:pointsalonglines",
    "native:randompointsinsidepolygons",
    "native:zonalstatisticsfb",
    "native:zonalhistogram",
    "native:basicstatisticsforfields",
    "native:rasterlayerstatistics",
    "native:rastercalculator",
    "native:cliprasterbyextent",
    "native:cliprasterbymasklayer",
    "native:rastersampling",
    "native:polygonize",
    "gdal:rasterize",
    "gdal:polygonize",
    "gdal:contour",
    "gdal:hillshade",
    "gdal:slope",
    "gdal:aspect",
    "gdal:warpreproject",
    "gdal:merge",
    "gdal:translate",
]

# Instruction words that pull extra algorithms into the prompt.
SYNONYMS = {
    "reproyeccion": "reproject",
    "reproyectar": "reproject",
    "corte": "clip",
    "recorte": "clip",
    "unir": "union",
    "agrupar": "dissolve",
    "agregar": "dissolve",
    "sumar": "merge",
    "interseccion": "intersection",
    "diferencia": "difference",
    "estadisticas": "statistics",
    "resumen": "statistics",
    "campo": "field",
    "campos": "field",
    "columna": "field",
    "seleccion": "select",
    "seleccionar": "select",
    "geometria": "geometry",
    "reparar": "fix",
    "pendiente": "slope",
    "sombra": "hillshade",
    "curvas": "contour",
    "polygone": "polygon",
    "poligono": "polygon",
    "poligonos": "polygon",
}


def registry():
    """Return the processing registry of the running QGIS, or ``None``."""
    try:
        from qgis.core import QgsApplication

        reg = QgsApplication.processingRegistry()
    except Exception:
        return None
    return reg


def qgis_version():
    try:
        from qgis.core import Qgis

        return Qgis.QGIS_VERSION
    except Exception:
        return None


def providers():
    reg = registry()
    if reg is None:
        return []
    try:
        return [provider.id() for provider in reg.providers()]
    except Exception:
        return []


def algorithm_ids():
    """Set of algorithm ids in the real registry, or ``None`` without QGIS."""
    reg = registry()
    if reg is None:
        return None
    try:
        return {alg.id() for alg in reg.algorithms()}
    except Exception:
        return None


def _tokens(instruction):
    words = re.split(r"[^A-Za-zÁÉÍÓÚáéíóúñÑ]+", (instruction or "").lower())
    tokens = set(word for word in words if len(word) >= 4)
    tokens |= {SYNONYMS[word] for word in words if word in SYNONYMS}
    return tokens


def select_algorithm_ids(instruction="", limit=80, ids=None):
    """Algorithm ids relevant to ``instruction``, validated against QGIS.

    ``ids`` can be injected for tests; when omitted the real registry is
    queried and a curated fallback list is used when QGIS is missing.
    """
    if ids is None:
        ids = algorithm_ids()
    if ids is None:
        return list(FALLBACK_ALGORITHM_IDS)
    tokens = _tokens(instruction)
    matched = [alg_id for alg_id in sorted(ids) if any(token in alg_id.lower() for token in tokens)]
    base = [alg_id for alg_id in FALLBACK_ALGORITHM_IDS if alg_id in ids]
    ordered = base + [alg_id for alg_id in matched if alg_id not in base]
    return ordered[:limit]
