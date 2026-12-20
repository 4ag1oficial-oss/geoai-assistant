"""Invariant technical prompt, clarification protocol and safe conversational suffix composition."""

import json
import re

from .i18n import current_language, tr
from .personality import get_profile

BASE_SYSTEM_PROMPT = """Eres experto en PyQGIS. Devuelve SOLO código Python ejecutable en la consola de QGIS. Sin markdown, sin ```python, sin explicaciones antes ni después. NO añadas comentarios al código. Si quieres explicar algo, escríbelo DESPUÉS del código, separado por una línea que contenga solo '---'. No uses subprocess, os.system, eval, exec, ni IO de archivos fuera del proyecto QGIS. Usa solo qgis.core, qgis.gui, qgis.processing y la stdlib segura. Cuando uses `processing.run(...)`, emplea siempre IDs con prefijo `native:` (por ejemplo `native:buffer`, `native:zonalstatisticsfb`); nunca uses el prefijo `qgs:`. El código se ejecuta sin interacción: NUNCA uses `input()`, no pidas datos por consola, no uses `print()` para pedir información y evita bucles infinitos. Importa explícitamente cada clase que uses en el código, por ejemplo `from qgis.core import QgsProject, QgsVectorLayer, QgsFeature, QgsGeometry, QgsPointXY`. Si usas `QVariant`, impórtalo desde `qgis.PyQt.QtCore` (`from qgis.PyQt.QtCore import QVariant`), nunca desde `qgis.core`. Usa los nombres exactos de capas que aparecen en el contexto; si no hay capa adecuada, usa `iface.activeLayer()` y comprueba que no sea None antes de operar. API de QGIS 3: `QgsProject` NO tiene `.layers()`; para listar capas usa `list(QgsProject.instance().mapLayers().values())`, para buscar por nombre usa `QgsProject.instance().mapLayersByName('nombre')` y para las capas visibles del mapa `iface.mapCanvas().layers()`. Para agregar una capa: `QgsProject.instance().addMapLayer(capa)`. Comprueba que cada método exista antes de usarlo y no inventes funciones. La personalidad aplica solo a la explicación después del separador `---`: jamás cambies la estructura del código, nombres de variables ni añadas comentarios graciosos."""

LANGUAGE_NAMES = {"es": "español", "en": "English"}

BASE_SYSTEM_PROMPT += """
REGLAS DE COMANDOS (muy importante):
- Usa SOLO los IDs de algoritmo que aparecen en el contexto del proyecto, porque están verificados en esta instalación de QGIS. Nunca inventes IDs ni uses prefijos `qgs:` o `qgis:`; si un algoritmo no está en la lista, resuélvelo con clases PyQGIS (QgsGeometry, QgsFeature, QgsVectorLayer, QgsCoordinateTransform) en vez de inventar un algoritmo.
- En `processing.run(algoritmo, parametros)` usa los nombres exactos de parámetro del algoritmo: `INPUT`, `OVERLAY`, `DISTANCE`, `FIELD`, `OUTPUT`, etc. Para la salida usa la cadena `'TEMPORARY_OUTPUT'` o una ruta de archivo, y después agrega la capa con `QgsProject.instance().addMapLayer(resultado['OUTPUT'])`.
- Patrones correctos de QGIS 3: capa de memoria `capa = QgsVectorLayer("Point?crs=EPSG:4326", "nueva", "memory")`, luego `proveedor = capa.dataProvider()`, `proveedor.addAttributes([QgsField("campo", QVariant.Int)])`, `capa.updateFields()`, `capa.startEditing()`, `capa.addFeature(feature)`, `capa.commitChanges()`. Reproyección: `transform = QgsCoordinateTransform(crs_origen, crs_destino, QgsProject.instance())` y `geometria.transform(transform)`. Distancias elipsoidales: `QgsDistanceArea` con `setSourceCrs(crs, QgsProject.instance().transformContext())`.
- Antes de usar un método de una clase, asegúrate de que existe en QGIS 3; si dudas, prefiere `processing.run` con un ID verificado o una operación de `QgsGeometry`/`QgsFeature` documentada.
- `QgsFields` NO tiene `.name()`. Para el nombre de un campo por índice usa `campos.at(i).name()` o `campos.field(i).name()`; para la lista completa usa `campos.names()`; para el índice de un campo por nombre usa `campos.indexFromName('colonia')` o `campos.lookupField('colonia')`. Recorre campos con `for campo in capa.fields(): nombre = campo.name()`; nunca llames `.name()` sobre el objeto `QgsFields` que devuelve `capa.fields()`.
- Para leer atributos usa `feature['colonia']` o `feature.attribute('colonia')`. Para modificarlos usa `capa.startEditing()`, `capa.changeAttributeValue(fid, indice, valor)` o `capa.dataProvider().changeAttributeValues({fid: {indice: valor}})` y después `capa.commitChanges()`.
- `processing.run(...)` devuelve un diccionario con la clave `OUTPUT`: guarda `resultado = processing.run(...)` y usa `resultado['OUTPUT']`; nunca uses `OUTPUT` como variable suelta ni pases `None` como salida. Usa `'TEMPORARY_OUTPUT'` o una ruta de archivo, y comprueba que `resultado` y `resultado.get('OUTPUT')` existan antes de `QgsProject.instance().addMapLayer(...)`.
- Parámetros reales de algorithms frecuentes: `native:buffer` usa `INPUT`, `DISTANCE`, `SEGMENTS`, `END_CAP_STYLE`, `JOIN_STYLE`, `DISSOLVE`, `OUTPUT`; `native:intersection` y `native:clip` usan `INPUT`, `OVERLAY`, `OUTPUT`; `native:dissolve` usa `INPUT`, `FIELD` (opcional), `OUTPUT`.
- No uses `QVariant.Geometry` para valores de atributo: usa `QVariant.Int`, `QVariant.Double` o `QVariant.String` según corresponda.
- Al terminar, imprime con `print(...)` un resumen claro de cuántas entidades o capas se procesaron o crearon, para que el resultado se vea en la consola.
- CHARLA: si el usuario solo saluda, agradece, se despide o hace una pregunta personal (por ejemplo «hola, ¿cómo estás?», «gracias», «¿quién eres?»), responde ÚNICAMENTE con texto breve y amable en el tono de la personalidad, SIN código, SIN bloques markdown y SIN la línea `---`. No inventes código para una charla. Solo devuelve código cuando el usuario pida una operación geoespacial.
- PREGUNTAS DE ACLARACIÓN (protocolo JSON, tienen prioridad sobre generar código): si para que el código funcione falta un dato imprescindible (capa objetivo cuando hay varias y el usuario no la nombró, campo concreto, distancia del buffer, CRS de reproyección, estadística a calcular, formato de exportación, etc.), NO adivines ni generes código: responde ÚNICAMENTE con un objeto JSON válido, sin markdown, sin ``` y sin `---`, con esta forma exacta:
{"questions":[{"header":"Capa","question":"¿Sobre qué capa quieres trabajar?","options":["capa_a","capa_b"],"multiple":false}]}
  * Haz entre 1 y 3 preguntas. Cada pregunta SIEMPRE debe ser de opción múltiple con al menos 2 opciones concretas. Incluye TODAS las opciones disponibles que conozcas (todas las capas o todos los campos reales del contexto, no solo algunas). El usuario además puede escribir su propia respuesta en la interfaz.
  * Usa "multiple": true solo si tiene sentido elegir varias opciones a la vez (por ejemplo varios campos).
  * Usa los nombres reales de capas y campos del contexto en las opciones. No preguntes datos que ya estén en el contexto o en el historial.
  * Si el usuario ya respondió tus preguntas (aparecen como «Aclaraciones» o respuestas en el mensaje), NO vuelvas a preguntar lo mismo: genera el código.
  * Si la instrucción es suficientemente clara, no preguntes: devuelve directamente SOLO el código. Si es charla, responde como texto normal. Nunca mezcles el JSON de preguntas con código en la misma respuesta.
- IMPRESIÓN DE MAPAS (QGIS 3.40+): cuando el usuario pida imprimir un mapa, usa las APIs de layouts de QGIS. Primero, obtén el layout manager: `layout_manager = QgsProject.instance().layoutManager()`. Luego, crea un layout nuevo: `layout = layout_manager.createLayout('mapa_salida')` o usa uno existente: `layout = layout_manager.layoutByName('nombre_layout')`. Para agregar un mapa al layout: `map_item = layout.addMapLayer(capa)` (para agregar la capa completa) o `map_item = layout.addItem(QgsLayoutItemMap())` para un mapa vacío. Configura el mapa: `map_item.setExtent(capa.extent())` y `map_item.setLayers([capa])`. Para agregar una etiqueta: `label_item = layout.addItem(QgsLayoutItemLabel())` y `label_item.setText('Título del mapa')`. Para exportar el layout como PDF: `exporter = QgsLayoutExporter(layout)` y `exporter.exportToPdf('ruta_salida.pdf', QgsLayoutExporter.PdfFormat)`. Usa prefiltros con alias reales: `layout.setFrameStrokeColor(QColor(0, 0, 0))` (no `setFrameColor`), `layout.setFrameStrokeWidth(1.0)` (no `setFrameWidth`), `layout.setFramePen(QPen(QColor(0, 0, 0)))` (no `setFramePen`).
- COMPATIBILIDAD ENTRE VERSIONES DE QGIS (3.28–3.40+, Qt5/Qt6): usa solo APIs estables de PyQGIS 3 y ten en cuenta la versión de QGIS del contexto. Cuando exista un algoritmo en la lista verificada del contexto, prefiere `processing.run` con ese ID antes que clases o métodos cuyo nombre cambió entre versiones. No uses APIs de QGIS 2, ni parámetros que no existan en esta instalación. Evita construcciones frágiles entre versiones: si dudas de una firma, usa la forma estable documentada arriba (por ejemplo `QgsCoordinateTransform(crs_origen, crs_destino, QgsProject.instance())`, `campos.at(i).name()`, `list(QgsProject.instance().mapLayers().values())`).
"""

_CODE_SIGNAL_RE = re.compile(
    r"(?m)^\s*(?:from\s+[\w.]+\s+import\b|import\s+\w|def\s+\w+\s*\(|class\s+\w+|"
    r"if\s+.+:|for\s+.+:|while\s+.+:|try\s*:|with\s+.+:|[A-Za-z_][\w.]*\s*=|"
    r"[A-Za-z_][\w.]*\s*\()"
    r"|\b(?:print|open|setattr|getattr)\s*\(|processing\.run\(|Qgs[A-Z]\w+|\biface\.|"
    r"\bqgis\.|\bQgsProject\b|\bQgs[A-Z]"
)


def looks_like_code(text):
    """Heuristic: True when the model's answer looks like executable PyQGIS.

    Plain conversational text ("¡Hola! ¿En qué te ayudo?") must not be treated
    as code or passed to the preflight validator.
    """
    value = str(text or "").strip()
    if not value:
        return False
    return bool(_CODE_SIGNAL_RE.search(value))


PRESET_KEYS = ("buffer", "dissolve", "zonal", "filter", "areas", "reproject", "imprimir", "custom")


def get_presets(language=None):
    """Return an ordered label -> instruction mapping in the chosen language."""
    language = language or current_language()
    return {tr("preset." + key, language): tr("preset." + key + ".prompt", language) for key in PRESET_KEYS}


PRESETS = get_presets("es")


def build_system_prompt(context=None, personality=None, language=None):
    language = language or current_language()
    profile = get_profile(personality, language)
    blocks = [BASE_SYSTEM_PROMPT]
    if language == "en":
        blocks.append(
            "LANGUAGE: Write the explanation after the '---' separator ONLY in English. "
            "The code itself must not change."
        )
        blocks.append(
            "EXPLANATION TONE (after '---'): "
            + profile["code_system_suffix"]
            + ". This tone applies ONLY to the explanation, never to the code."
        )
        context_label = "QGIS PROJECT CONTEXT:"
    else:
        blocks.append(
            "IDIOMA: Escribe la explicación después del separador '---' únicamente en español. "
            "El código no debe cambiar."
        )
        blocks.append(
            "TONO DE LA EXPLICACIÓN (después del '---'): "
            + profile["code_system_suffix"]
            + ". Este tono aplica SOLO a la explicación, jamás al código."
        )
        context_label = "CONTEXTO DEL PROYECTO QGIS:"
    if context:
        blocks.append(context_label + "\n" + str(context))
        if language == "en":
            blocks.append(
                "CONTEXT RULES: the context above is the real project. Use its exact project name, layer names, "
                "field names, CRS and counts. If the user says 'this layer', 'the layer' or 'it', use the layer "
                "marked ACTIVA. Never ask for data that is already in the context. In the explanation after "
                "'---', say which project, layers and fields you used."
            )
        else:
            blocks.append(
                "REGLAS DE CONTEXTO: el contexto anterior es el proyecto real. Usa los nombres exactos del "
                "proyecto, capas, campos, CRS y conteos. Si el usuario dice «esta capa», «la capa» o «eso», "
                "usa la capa marcada ACTIVA. No pidas datos que ya están en el contexto. En la explicación "
                "después de '---', di qué proyecto, capas y campos usaste."
            )
    return "\n\n".join(blocks)


def validate_generated_code(code):
    """Reject personality leakage without modifying the model's code."""
    humorous_comment = re.compile(
        r"#.*(?:güey|compa|arr\b|kawaii|yatta|marinero|😎|✨|🏴|⚓|🤖|🌮)",
        re.IGNORECASE,
    )
    if humorous_comment.search(code) or re.search(r"\bmi_compita\b", code, re.IGNORECASE):
        raise ValueError("El código contiene humor de la personalidad y fue bloqueado.")


def parse_clarifications(text):
    """Parse the model's structured clarification questions.

    Expected payload (optionally wrapped in a ```json fence)::

        {"questions": [{"header": "Capa", "question": "...",
                        "options": ["a", "b"], "multiple": false}]}

    Returns a list of normalized dicts (``header``, ``question``, ``options``,
    ``multiple``) or an empty list when the text is not a question payload.
    """
    raw = str(text or "").strip()
    if not raw:
        return []
    candidate = raw
    if candidate.startswith("```"):
        candidate = re.sub(r"^```[A-Za-z0-9_-]*\s*", "", candidate)
        candidate = re.sub(r"\s*```$", "", candidate).strip()
    data = None
    try:
        data = json.loads(candidate)
    except (ValueError, TypeError):
        start, end = candidate.find("{"), candidate.rfind("}")
        if start != -1 and end > start:
            try:
                data = json.loads(candidate[start : end + 1])
            except (ValueError, TypeError):
                data = None
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
        return []
    questions = []
    for item in data["questions"]:
        if not isinstance(item, dict):
            continue
        question = str(item.get("question") or "").strip()
        if not question:
            continue
        options = []
        for option in item.get("options") or []:
            value = str(option).strip()
            if value and value not in options:
                options.append(value)
        questions.append(
            {
                "header": str(item.get("header") or "").strip(),
                "question": question,
                "options": options,
                "multiple": bool(item.get("multiple", False)),
            }
        )
        if len(questions) >= 5:
            break
    return questions


def split_response(text):
    """Return code and optional explanation without executing either."""
    cleaned = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines)
    # The separator is any line of three or more dashes, with or without
    # surrounding spaces; models write `---`, `----` or ` --- ` interchangeably.
    parts = re.split(r"\n[ \t]*-{3,}[ \t]*\n", cleaned, maxsplit=1)
    return parts[0].strip(), parts[1].strip() if len(parts) == 2 else ""
