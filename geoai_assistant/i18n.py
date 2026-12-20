"""Lightweight Spanish/English localization for the whole plugin.

Design goals
------------
- Terminal-style section headers ("▸ 1. CONTEXT", "> Ready.") stay as the
  visual signature of the plugin. They live as plain text so the hacker look
  survives even when all icons are disabled.
- Every decorative glyph lives in a single ``ICONS`` registry so themes, tests
  and translators can treat icons uniformly. Users can disable them globally
  with QSettings ``ui/icons = false``.
- New locales can be added at runtime via ``register_language()``.
- ``tr()`` keeps its original signature (``tr(key, language, **kwargs)``) so
  existing call sites do not need to change. A new ``icons=`` keyword lets
  callers force or suppress icon injection per call.

Usage
-----
    tr("dock.button.send")              # -> "🚀 Enviar"
    tr("dock.button.send", icons=False) # -> "Enviar"
    tr("error.410", model="x", prefix="...")  # {placeholder} interpolation
"""

from __future__ import annotations

from .settings import bool_setting, setting

DEFAULT_LANGUAGE = "es"
FALLBACK_CHAIN = ("es", "en")
LANGUAGES = {"es": "Español", "en": "English"}

# --------------------------------------------------------------- icons
# One registry, one style. Kept deliberately small: a few consistent glyphs
# read better than a wall of emoji. Directional arrows (←, →) stay hardcoded
# in the strings because they are directional, not decorative.
#
# IMPORTANT: token names here must NOT clash with placeholder names used in
# strings (e.g. {error}, {count}, {model}, {status}, {message}, {prefix},
# {endpoint}, {title}, {line}, {suggestion}, {state}, {profile}, {missing},
# {lines}, {statements}, {where}). The 'fail' name is used instead of 'error'
# for exactly this reason.
ICONS = {
    # Actions
    "send": "🚀",
    "stop": "■",
    "run": "▶",
    "save": "💾",
    "copy": "⧉",
    "edit": "✎",
    "delete": "🗑",
    "undo": "↶",
    "clear": "⌫",
    "refresh": "⟳",
    "next": "→",
    # Status
    "ok": "✔",
    "fail": "✖",
    "warn": "⚠",
    "info": "ℹ",
    "check": "✓",
    # Chrome
    "add": "＋",
    "more": "⋯",
    "menu": "▾",
    "close": "✕",
    # Domain
    "settings": "⚙",
    "history": "⏱",
    "memory": "🧠",
    "welcome": "🌮",
    "axo": "🦎",
}


def icons_enabled():
    """Global toggle for icon injection (QSettings key ``ui/icons``)."""
    return bool_setting("ui/icons", True)


def icon(name, default=""):
    """Return the glyph for ``name``, or ``default`` if unknown/disabled."""
    if not icons_enabled():
        return ""
    return ICONS.get(name, default)


# ------------------------------------------------------------- registry
STRINGS = {}
"""Translations. Populated below and by ``register_language()``."""


def register_language(code, label, strings):
    """Add or replace a language at runtime.

    Parameters
    ----------
    code:
        Short tag ("fr", "pt-BR"). Stored in QSettings as ``ui/language``.
    label:
        Human-readable label for the settings combo box.
    strings:
        Dict of translations. Missing keys fall back through FALLBACK_CHAIN.
    """
    LANGUAGES[code] = label
    STRINGS[code] = dict(strings)


def languages():
    """Return the current LANGUAGES mapping (kept for backward compat)."""
    return LANGUAGES


def all_keys():
    """Return every key defined in any language. Useful for tests that check
    the es/en tables stay in sync."""
    keys = set()
    for table in STRINGS.values():
        keys.update(table.keys())
    return keys


# --------------------------------------------------------------- lookup
def _lookup(key, language):
    """Resolve ``key`` through the language chain, then fall back to the key."""
    for code in (language, *FALLBACK_CHAIN, DEFAULT_LANGUAGE):
        if code and code in STRINGS and key in STRINGS[code]:
            return STRINGS[code][key]
    return key


def _format(text, kwargs):
    """Apply ``{placeholder}`` values, swallowing missing keys gracefully."""
    if not kwargs:
        return text
    try:
        return text.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return text


def _inject_icons(text, force=None):
    """Replace ``{icon_name}`` tokens with their glyph from ``ICONS``.

    ``force=None`` defers to the global ``ui/icons`` switch; pass ``True`` to
    always inject or ``False`` to always strip the tokens.
    """
    if "{" not in text:
        return text
    enabled = icons_enabled() if force is None else bool(force)
    for name, glyph in ICONS.items():
        token = "{" + name + "}"
        if token not in text:
            continue
        if enabled:
            text = text.replace(token, glyph)
        else:
            # Strip the icon token and its trailing separator so disabling
            # icons leaves clean labels ("Enviar", not " Enviar").
            text = text.replace(token + " ", "").replace(token, "")
    return text


def current_language():
    language = str(setting("ui/language", DEFAULT_LANGUAGE) or DEFAULT_LANGUAGE)
    return language if language in LANGUAGES else DEFAULT_LANGUAGE


def tr(key, language=None, *, icons=None, **kwargs):
    """Translate ``key``.

    Parameters
    ----------
    key:
        Identifier, e.g. "dock.button.back".
    language:
        Override; None uses ``current_language()``.
    icons:
        None  → defer to ``icons_enabled()``.
        True  → force injection even when globally disabled.
        False → never inject, even if globally enabled.
    **kwargs:
        Values for ``{placeholder}`` tokens (e.g. ``count=3``).
    """
    lang = language or current_language()
    text = _lookup(key, lang)
    # Icons are injected before interpolating kwargs: strings may combine an
    # icon token with placeholders (e.g. "{axo} AXO · {state}").
    text = _inject_icons(text, force=icons)
    return _format(text, kwargs)


# --------------------------------------------------------------- strings
STRINGS["es"] = {
    # ------------------------------------------------------------- Dock
    "dock.header": "> CONTEXTO → PROMPT → REVISAR",
    "dock.settings_tooltip": "{settings} Ajustes",
    "dock.settings.title": "{settings} Ajustes…",
    "dock.language_tooltip": "Idioma de la interfaz",
    "dock.ready": "> Listo.",
    "dock.section.context": "> 1. CONTEXTO",
    "dock.section.preset": "> Preset de análisis",
    "dock.section.prompt": "> 2. PROMPT",
    "dock.prompt_placeholder": "Escribe tu instrucción… usa @ para mencionar capas",
    "dock.section.review": "> 3. REVISAR CÓDIGO — NADA SE EJECUTA SOLO",
    "dock.section.explanation": "> Explicación",
    "dock.button.back": "← Atrás / Editar",
    "dock.button.next": "Continuar →",
    "dock.button.generate": "Generar código",
    "dock.button.execute": "Ejecutar código",
    "dock.button.cancel": "{close} Cancelar",
    "dock.button.history": "{history} Historial",
    "dock.title.context": "> 1/3 CONTEXTO",
    "dock.title.prompt": "> 2/3 PROMPT",
    "dock.title.review": "> 3/3 REVISAR",
    "dock.empty_prompt.title": "Prompt vacío",
    "dock.empty_prompt.text": "Escribe una instrucción o elige un preset.",
    "dock.confirm.title": "Confirmar ejecución",
    "dock.confirm.text": (
        "Revisaste el código visible. Ejecutar puede modificar tu proyecto QGIS.\n\n¿Confirmas la ejecución?"
    ),
    "dock.execute_error.title": "Error de ejecución",
    "dock.execute_error.text": "El código no se pudo ejecutar:\n{error}",
    "dock.execute_error.advice": (
        "Revisa el panel de código o pulsa «Reintentar con este error» para que AXO lo corrija. "
        "Si se crearon capas antes de fallar, puedes quitarlas con «Deshacer»."
    ),
    "dock.retry.button": "{refresh} Reintentar con este error",
    "dock.retry.instruction": (
        "Corrige el código anterior, que falló al ejecutarse en QGIS {version}. Error real:\n{error}\n"
        "Devuelve el código corregido y compatible con esta versión de QGIS, usando solo comandos "
        "verificados en la instalación (lista del contexto)."
    ),
    "dock.history.executed": "Código ejecutado",
    "dock.openai_ready": "> openai instalado. Prueba la conexión en Ajustes.",
    # Chat interface
    "dock.chat.title": "> AXOLOTE · AGENTE GEOAI",
    "dock.chat.you": "Tú",
    "dock.chat.axo": "AXO",
    "dock.chat.greeting": (
        "¡Hola! Soy AXO. Dime qué quieres hacer y te propongo el código. Nada se ejecuta sin tu confirmación."
    ),
    "dock.chat.context_title": "> Contexto del proyecto",
    "dock.chat.context_toggle": "Ver contexto",
    "dock.chat.code_title": "> Propuesta de código ",
    "dock.chat.error": "No pude completar la solicitud.",
    "dock.chat.executed": "{ok} ¡Listo! El código se ejecutó correctamente.",
    "dock.chat.executed_button": "{ok} Ejecutado",
    "dock.console.toggle": "Consola",
    "dock.console.title": "> Consola de resultados",
    "dock.console.clear": "{clear} Limpiar",
    "dock.console.copy": "{copy} Copiar",
    "dock.console.placeholder": "Aquí verás los print(), errores y resultados de cada ejecución.",
    "dock.console.start": "{run} Ejecutando código…",
    "dock.console.done": "{ok} Ejecución terminada. Capas nuevas: {count}.",
    "dock.console.failed": "{fail} Error de ejecución: {error}",
    "dock.console.stdout": "Salida:",
    "dock.console.stderr": "Errores:",
    "dock.console.empty": "(sin salida)",
    "dock.chat.code_placeholder": "El código que proponga AXO aparecerá aquí, junto a él.",
    "dock.chat.side_caption": "AXO te acompaña mientras revisas el código.",
    "dock.chat.side_ready": "Código listo. Revísalo y ejecútalo cuando quieras.",
    "dock.chat.side_error": "Algo salió mal. Revisa el mensaje y vuelve a intentar.",
    "dock.button.send": "{send} Enviar",
    "dock.button.stop": "{stop} Detener",
    "dock.chat.stopped": "Generación detenida. Puedes editar tu mensaje y volver a intentar.",
    "dock.chat.no_explanation": "Aquí tienes el código propuesto. Revísalo antes de ejecutarlo.",
    "dock.memory.label": "{memory} Memoria: {count} turno(s) · {where}",
    "dock.memory.project": "proyecto",
    "dock.memory.temp": "temporal",
    "dock.memory.save": "{memory} Guardar en proyecto",
    "dock.memory.clear": "{delete} Borrar",
    "dock.memory.saved": "Memoria guardada junto al proyecto.",
    "dock.memory.need_project": "Guarda primero el proyecto de QGIS (.qgz) para guardar la memoria a su lado.",
    "dock.memory.cleared": "Memoria borrada.",
    "dock.memory.clear_confirm.title": "Borrar memoria",
    "dock.memory.clear_confirm.text": "¿Borrar los {count} turno(s) guardados? Esta acción no se puede deshacer.",
    "dock.suggest.label": "Sugerencias:",
    "dock.suggest.none": "Selecciona una capa en QGIS para ver sugerencias.",
    "dock.chip.areas": "Áreas y distancias",
    "dock.chip.buffer": "Buffer",
    "dock.chip.reproject": "Reproyectar",
    "dock.chip.dissolve": "Disolver",
    "dock.chip.filter": "Por expresión",
    "dock.chip.stats": "Estadísticas",
    "dock.state.idle": "Repaso",
    "dock.state.thinking": "Pensando",
    "dock.state.success": "Feliz",
    "dock.state.error": "Alerta",
    "dock.activity.waiting": "Esperando tu respuesta…",
    "dock.activity.thinking": "AXO está pensando…",
    "dock.activity.generating": "Generando código…",
    "dock.activity.executing": "Ejecutando código…",
    "dock.activity.done": "Listo.",
    "dock.gear.tooltip": "{settings} Ajustes y acciones",
    "dock.history.tooltip": "{history} Historial de chats",
    "dock.history.title": "{history} Historial",
    "dock.history.new": "{add} Nuevo chat",
    "dock.history.empty": "Aún no hay chats guardados.",
    "dock.history.open": "{next} Abrir y continuar",
    "dock.history.rename": "{edit} Renombrar",
    "dock.history.delete": "{delete} Eliminar",
    "dock.history.delete_title": "Eliminar chat",
    "dock.history.delete_text": "¿Eliminar el chat «{title}»? Esta acción no se puede deshacer.",
    "dock.history.rename_title": "Renombrar chat",
    "dock.history.rename_label": "Nuevo título:",
    "dock.history.untitled": "Chat sin título",
    "dock.history.close_tooltip": "Cerrar historial",
    "dock.history.no_preview": "Sin mensajes todavía",
    "dock.profile.label": "Perfil: {profile}",
    "dock.chat.smalltalk.default": (
        "¡Con gusto! Cuando quieras, dime qué operación hacer con tus capas y te propongo el código."
    ),
    "dock.button.edit": "{edit} Editar",
    "dock.button.run": "{run} Ejecutar",
    "dock.button.copy": "{copy} Copiar",
    "dock.button.dry_run": "{check} Simular (Dry-Run)",
    "dock.button.undo": "{undo} Deshacer",
    "dock.button.run_qgis": "{run} Ejecutar en QGIS",
    "dock.chat.code_badge": "Solo lectura · Capa en memoria",
    "dock.copy.done": "Código copiado al portapapeles.",
    "dock.dryrun.title": "Dry-Run",
    "dock.dryrun.ok": "{ok} Dry-Run correcto: {lines} líneas y {statements} instrucciones válidas. No se ejecutó nada.",
    "dock.dryrun.failed": "El Dry-Run encontró un problema:\n{message}",
    "dock.dryrun.issues": "Problemas contra tu QGIS:",
    "dock.chat.verified": "Verificado contra tu QGIS",
    "dock.chat.warnings": "{count} aviso(s) de QGIS",
    "dock.button.more": "{more}",
    "dock.memory.tooltip": "{memory} Memoria: guardar en el proyecto o borrar",
    "dock.view.menu": "Vista {menu}",
    "dock.view.tooltip": "Ver contexto del proyecto o consola de resultados",
    "dock.console.menu": "{more}",
    "dock.console.menu_tooltip": "Consola: copiar o limpiar",
    "dock.clarify.prompt": "Respuesta rápida (o escríbela abajo):",
    "dock.clarify.answer": "{ok} Responder",
    "dock.clarify.generate_anyway": "Generar igual",
    "dock.clarify.cancel": "{close} Cancelar",
    "dock.clarify.status": "AXO necesita un dato para darte un código útil.",
    "dock.clarify.need_answer": "Elige una opción, escribe tu respuesta abajo o pulsa «Generar igual».",
    "dock.clarify.answer_placeholder": "Escribe tu respuesta…",
    "dock.clarify.empty": "Escribe o elige una respuesta.",
    "dock.clarify.ack": "Aclaración",
    "dock.undo.title": "Deshacer",
    "dock.undo.none": "No hay capas nuevas que deshacer.",
    "dock.undo.done": "Se quitaron {count} capa(s) creadas por la última ejecución.",
    "llm.repair.header": "Tu QGIS rechazó partes de este código. Devuelve SOLO el código corregido, usando únicamente clases, métodos e IDs de algoritmo que existen en QGIS (lista abajo).",
    "llm.repair.issue": "- Línea {line}: {message}",
    "llm.repair.suggestion": " Sugerencia: {suggestion}.",
    # --------------------------------------------------------- Settings
    "settings.title": "{settings} Ajustes — GeoAI",
    "settings.tab.connection": "Conexión",
    "settings.tab.appearance": "Apariencia",
    "settings.appearance.group": "Tema y personalidad",
    "settings.group.api": "API compatible con OpenAI",
    "settings.api.key": "API Key",
    "settings.api.endpoint": "Endpoint",
    "settings.api.model": "Modelo",
    "settings.api.detect": "{refresh} Detectar modelos disponibles",
    "settings.api.test": "{check} Probar conexión",
    "settings.api.install": "{refresh} Instalar / reparar dependencia openai",
    "settings.api.testing": "Probando…",
    "settings.api.querying": "Consultando modelos…",
    "settings.dep.installed": "Dependencia openai: <b>instalada</b> {ok}",
    "settings.dep.missing": "Dependencia openai: <b>no instalada</b> {fail}",
    "settings.appearance.theme": "Tema",
    "settings.appearance.personality": "Personalidad del asistente",
    "settings.appearance.language": "Idioma de la interfaz",
    "settings.appearance.icons": "Mostrar iconos en la interfaz",
    "settings.custom.group": "Perfil personalizado",
    "settings.custom.suffix": "Tono",
    "settings.custom.suffix_placeholder": "Tono de la explicación, nunca del código",
    "settings.custom.success": "Éxito",
    "settings.custom.success_placeholder": "Un mensaje de éxito por línea",
    "settings.custom.error": "Error",
    "settings.custom.error_placeholder": "Un mensaje de error por línea",
    "settings.axo.group": "{axo} Mascota AXO",
    "settings.axo.show": "Mostrar AXO",
    "settings.axo.choose": "{axo} Elegir carpeta de iconos de AXO",
    "settings.axo.help": "¿Cómo preparo mi carpeta?",
    "settings.axo.help_url": "README.es.md#axo",
    "settings.welcome": "Mostrar diálogo de bienvenida",
    "settings.save": "{save} Guardar",
    "settings.cancel": "{close} Cancelar",
    "settings.models.empty.title": "Modelos",
    "settings.models.empty.text": "El proveedor no devolvió modelos disponibles.",
    "settings.models.choose.title": "Modelos disponibles",
    "settings.models.choose.label": "Elige un modelo para generar PyQGIS:",
    "settings.models.failed.title": "No se pudieron listar los modelos",
    "settings.missing_openai.title": "Falta openai",
    "settings.missing_openai.text": ("La librería openai no está instalada.\n¿Instalarla ahora en el Python de QGIS?"),
    "settings.retired.title": "Modelo retirado",
    "settings.retired.question": "¿Quieres consultar los modelos disponibles ahora?",
    "settings.test.title": "Prueba de conexión",
    "settings.test.ok": "{ok} Conexión correcta",
    "settings.icons.dialog": "Carpeta de iconos AXO",
    "settings.icons.incomplete.title": "Iconos incompletos",
    "settings.icons.incomplete.text": (
        "Faltan archivos (o sus equivalentes SVG):\n{missing}\n\n"
        "¿Usar esta carpeta con fallbacks para los estados faltantes?"
    ),
    # ------------------------------------------------------------ Welcome
    "welcome.title": "¡Llegó GeoAI! {welcome}",
    "welcome.question": "> ¿Qué quieres hacer hoy?",
    "welcome.go": "¡Vamos! {send}",
    "welcome.settings": "{settings} Ajustes primero",
    "welcome.no": "Hoy no, gracias",
    "welcome.never": "No mostrar este saludo de nuevo",
    # -------------------------------------------------------------- AXO
    "axo.state.idle": "AXO descansando",
    "axo.state.thinking": "AXO está pensando",
    "axo.state.success": "AXO está feliz",
    "axo.state.error": "AXO está preocupado",
    "axo.state.welcome": "AXO te da la bienvenida",
    "axo.state.happy": "AXO está contentísimo",
    "axo.state.sad": "AXO está triste",
    "axo.state.sleepy": "AXO tiene sueño",
    "axo.state.surprised": "AXO está sorprendido",
    "axo.state.angry": "AXO está enojado",
    "axo.tooltip": "{axo} AXO · {state}",
    # ----------------------------------------------------------- Plugin
    "plugin.dependency.title": "Dependencia necesaria",
    "plugin.dependency.text": "GeoAI necesita la librería <b>openai</b> para conectarse al modelo.",
    "plugin.dependency.info": (
        "¿Instalarla ahora en el Python de QGIS? Se instalará en tu carpeta de usuario "
        "y no modifica el repositorio ni guarda tu API key."
    ),
    "plugin.dependency.detail": "Comando manual:",
    "plugin.legal.title": "Aviso legal",
    "plugin.legal.text": (
        "La IA puede generar código incorrecto o peligroso. Revisa siempre el código. "
        "Tú eres responsable de ejecutarlo y de tus datos.\n\n"
        "AI output can be unsafe. Always review code before execution.\n\n¿Aceptas?"
    ),
    # ------------------------------------------------------------ Errors
    "error.api_key": "Configura una API key en Ajustes.",
    "error.missing_openai": (
        "Falta la dependencia openai. Abre Ajustes y pulsa «Instalar / reparar dependencia openai»."
    ),
    "error.empty_instruction": "Escribe una instrucción antes de continuar.",
    "error.empty_response": "El modelo devolvió una respuesta vacía.",
    "error.contact_model": "No se pudo contactar el modelo",
    "error.test_failed": "Prueba de conexión fallida",
    "error.list_models": "No se pudieron listar los modelos",
    "error.410": (
        "{prefix}: el modelo «{model}» fue retirado por el proveedor (HTTP 410). "
        "Abre Ajustes y pulsa «Detectar modelos disponibles»."
    ),
    "error.404": (
        "{prefix}: no se encontró el modelo «{model}» (HTTP 404). Detecta los modelos disponibles o revisa el endpoint."
    ),
    "error.401": "{prefix}: API key inválida o sin permisos (HTTP {status}).",
    "error.429": "{prefix}: límite de solicitudes o créditos agotados (HTTP 429).",
    "error.invalid_request": (
        "{prefix}: la solicitud fue rechazada (HTTP {status}). Revisa que el modelo "
        "«{model}» exista y que el endpoint termine en /v1."
    ),
    "error.timeout": (
        "{prefix}: el modelo tardó demasiado en responder. Revisa tu conexión o "
        "intenta de nuevo; también puedes elegir un modelo más rápido en Ajustes."
    ),
    "error.connection": (
        "{prefix}: no se pudo conectar con el servidor. Comprueba el endpoint "
        "(debe empezar por https:// y terminar en /v1) y tu conexión a internet. "
        "Si trabajas sin internet, consulta el README para instalar openai manualmente."
    ),
    "error.endpoint": (
        "El endpoint no es válido: «{endpoint}». Debe ser una URL como https://integrate.api.nvidia.com/v1."
    ),
    "error.generic": "{prefix}: {message}",
    # ----------------------------------------------------------- Presets
    "preset.buffer": "Un buffer de 500 m",
    "preset.buffer.prompt": "Crea un buffer de 500 metros sobre la capa activa y añade el resultado al proyecto.",
    "preset.dissolve": "Disolver la capa activa",
    "preset.dissolve.prompt": "Disuelve todas las geometrías de la capa activa y añade el resultado al proyecto.",
    "preset.zonal": "Estadísticas zonales",
    "preset.zonal.prompt": ("Calcula estadísticas zonales con las capas disponibles y añade el resultado al proyecto."),
    "preset.filter": "Filtrar por atributo",
    "preset.filter.prompt": "Filtra la capa activa por un atributo relevante y muestra el resultado.",
    "preset.areas": "Calcular áreas y distancias",
    "preset.areas.prompt": "Calcula áreas y distancias en un CRS métrico apropiado para la capa activa.",
    "preset.reproject": "Reproyectar a EPSG:4326",
    "preset.reproject.prompt": "Reproyecta la capa activa a EPSG:4326 y añade el resultado al proyecto.",
    "preset.imprimir": "Imprimir mapa",
    "preset.imprimir.prompt": "Crea un layout de mapa con la capa activa y exporta como PDF. Usa QgsLayoutExporter.exportToPdf() con QgsLayoutItemMap y QgsLayoutItemLabel.",
    "preset.custom": "Escribir mi propio prompt",
    "preset.custom.prompt": "",
    # ------------------------------------------- Code card states & menus
    "dock.chat.state.generating": "{refresh} Generando…",
    "dock.chat.state.ready": "> Código listo",
    "dock.chat.state.dryrun_ok": "{ok} Dry-Run correcto",
    "dock.chat.state.dryrun_warn": "{warn} {count} aviso(s)",
    "dock.chat.state.executing": "{run} Ejecutando…",
    "dock.chat.state.executed": "{ok} Ejecutado · {count} capa(s) nueva(s)",
    "dock.chat.state.error": "{fail} Error",
    "dock.chat.state.undone": "{undo} Deshecho",
    "dock.button.new_query": "{add} Nueva consulta",
    "dock.button.retry": "{refresh} Reintentar con este error",
    "dock.button.edit_code": "{edit} Editar código",
    "dock.button.edit_prompt": "{edit} Editar prompt",
    "dock.button.export": "{save} Exportar .py",
    "dock.badge.readonly": "Solo lectura",
    "dock.badge.editable": "{edit} Editable",
    "dock.editor.copy": "{copy} Copiar",
    "dock.editor.select_all": "Seleccionar todo",
    "dock.editor.dry_run": "{check} Simular selección",
    "dock.editor.run": "{run} Ejecutar código",
    "dock.button.more_tooltip": "Más acciones: editar, copiar, simular, ejecutar, deshacer, consola e historial",
    "dock.undo.tooltip": "Deshacer (elimina {count} capa(s) creada(s))",
    "dock.console.action_tooltip": "Mostrar u ocultar la consola de resultados",
    "dock.chat.export.title": "Exportar código",
    "dock.chat.export.filter": "Script de Python (*.py)",
    "dock.chat.export.done": "Código exportado a {path}",
    "dock.chat.export.failed": "No se pudo exportar el código: {error}",
    # ------------------------------------------------- Clarify (agent)
    "dock.clarify.header_hint": "{header}",
    "dock.clarify.multiple_hint": "Puedes elegir varias opciones o escribir la tuya.",
    "dock.clarify.choose_or_type": "Elige una o varias opciones, escribe tu respuesta o pulsa «Generar igual».",
    "dock.clarify.no_options": "Escribe tu respuesta abajo.",
    "dock.clarify.confirm_selection": "{check} Responder selección",
    # ------------------------------------------------------- Runtime hints
    "error.runtime.hint": "Posible causa: {hint}",
    "llm.repair.environment": "Entorno verificado: QGIS {version}. IDs de algoritmo disponibles en esta instalación: {algorithms}",
    "llm.clarify.followup": "Respuestas a tus preguntas de aclaración:\n{answers}\nGenera ahora el código con estos datos.",
}

STRINGS["en"] = {
    # ------------------------------------------------------------- Dock
    "dock.header": "> CONTEXT → PROMPT → REVIEW",
    "dock.settings_tooltip": "{settings} Settings",
    "dock.settings.title": "{settings} Settings…",
    "dock.language_tooltip": "Interface language",
    "dock.ready": "> Ready.",
    "dock.section.context": "> 1. CONTEXT",
    "dock.section.preset": "> Analysis preset",
    "dock.section.prompt": "> 2. PROMPT",
    "dock.prompt_placeholder": "Describe what you want to do with your layers… use @ to mention layers",
    "dock.section.review": "> 3. REVIEW CODE — NOTHING RUNS BY ITSELF",
    "dock.section.explanation": "> Explanation",
    "dock.button.back": "← Back / Edit",
    "dock.button.next": "Continue →",
    "dock.button.generate": "Generate code",
    "dock.button.execute": "Run code",
    "dock.button.cancel": "{close} Cancel",
    "dock.button.history": "{history} History",
    "dock.title.context": "> 1/3 CONTEXT",
    "dock.title.prompt": "> 2/3 PROMPT",
    "dock.title.review": "> 3/3 REVIEW",
    "dock.empty_prompt.title": "Empty prompt",
    "dock.empty_prompt.text": "Write an instruction or choose a preset.",
    "dock.confirm.title": "Confirm execution",
    "dock.confirm.text": (
        "You reviewed the visible code. Running it may modify your QGIS project.\n\nConfirm execution?"
    ),
    "dock.execute_error.title": "Execution error",
    "dock.execute_error.text": "The code could not run:\n{error}",
    "dock.execute_error.advice": (
        "Review the code panel or click «Retry with this error» so AXO fixes it. "
        "If layers were created before the failure, remove them with «Undo»."
    ),
    "dock.retry.button": "{refresh} Retry with this error",
    "dock.retry.instruction": (
        "Fix the previous code, which failed while running in QGIS {version}. Real error:\n{error}\n"
        "Return the corrected code compatible with this QGIS version, using only commands "
        "verified in the installation (context list)."
    ),
    "dock.history.executed": "Code executed",
    "dock.openai_ready": "> openai installed. Test the connection in Settings.",
    "dock.chat.title": "> AXOLOTE · GEOAI AGENT",
    "dock.chat.you": "You",
    "dock.chat.axo": "AXO",
    "dock.chat.greeting": (
        "Hey! I'm AXO. Tell me what you want to do with your layers and I'll propose the code. "
        "Nothing runs without your confirmation."
    ),
    "dock.chat.context_title": "> Project context",
    "dock.chat.context_toggle": "View context",
    "dock.chat.code_title": "> Code proposal — nothing runs by itself",
    "dock.chat.error": "I could not complete the request.",
    "dock.chat.executed": "{ok} Done! The code ran successfully.",
    "dock.chat.executed_button": "{ok} Executed",
    "dock.console.toggle": "Console",
    "dock.console.title": "> Results console",
    "dock.console.clear": "{clear} Clear",
    "dock.console.copy": "{copy} Copy",
    "dock.console.placeholder": "print() output, errors and results from each run appear here.",
    "dock.console.start": "{run} Running code…",
    "dock.console.done": "{ok} Run finished. New layers: {count}.",
    "dock.console.failed": "{fail} Execution error: {error}",
    "dock.console.stdout": "Output:",
    "dock.console.stderr": "Errors:",
    "dock.console.empty": "(no output)",
    "dock.chat.code_placeholder": "The code AXO proposes will appear here, next to it.",
    "dock.chat.side_caption": "AXO stays with you while you review the code.",
    "dock.chat.side_ready": "Code ready. Review it and run it when you want.",
    "dock.chat.side_error": "Something went wrong. Check the message and try again.",
    "dock.button.send": "{send} Send",
    "dock.button.stop": "{stop} Stop",
    "dock.chat.stopped": "Generation stopped. You can edit your message and try again.",
    "dock.chat.no_explanation": "Here is the proposed code. Review it before running it.",
    "dock.memory.label": "{memory} Memory: {count} turn(s) · {where}",
    "dock.memory.project": "project",
    "dock.memory.temp": "temporary",
    "dock.memory.save": "{memory} Save to project",
    "dock.memory.clear": "{delete} Clear",
    "dock.memory.saved": "Memory saved next to the project.",
    "dock.memory.need_project": "Save the QGIS project (.qgz) first to store the memory next to it.",
    "dock.memory.cleared": "Memory cleared.",
    "dock.memory.clear_confirm.title": "Clear memory",
    "dock.memory.clear_confirm.text": "Clear the {count} saved turn(s)? This cannot be undone.",
    "dock.suggest.label": "Suggestions:",
    "dock.suggest.none": "Select a layer in QGIS to see suggestions.",
    "dock.chip.areas": "Areas and distances",
    "dock.chip.buffer": "Buffer",
    "dock.chip.reproject": "Reproject",
    "dock.chip.dissolve": "Dissolve",
    "dock.chip.filter": "By expression",
    "dock.chip.stats": "Statistics",
    "dock.state.idle": "Idle",
    "dock.state.thinking": "Thinking",
    "dock.state.success": "Happy",
    "dock.state.error": "Alert",
    "dock.activity.waiting": "Waiting for your answer…",
    "dock.activity.thinking": "AXO is thinking…",
    "dock.activity.generating": "Generating code…",
    "dock.activity.executing": "Running code…",
    "dock.activity.done": "Done.",
    "dock.gear.tooltip": "{settings} Settings and actions",
    "dock.history.tooltip": "{history} Chat history",
    "dock.history.title": "{history} History",
    "dock.history.new": "{add} New chat",
    "dock.history.empty": "No saved chats yet.",
    "dock.history.open": "{next} Open and continue",
    "dock.history.rename": "{edit} Rename",
    "dock.history.delete": "{delete} Delete",
    "dock.history.delete_title": "Delete chat",
    "dock.history.delete_text": "Delete chat «{title}»? This cannot be undone.",
    "dock.history.rename_title": "Rename chat",
    "dock.history.rename_label": "New title:",
    "dock.history.untitled": "Untitled chat",
    "dock.history.close_tooltip": "Close history",
    "dock.history.no_preview": "No messages yet",
    "dock.profile.label": "Profile: {profile}",
    "dock.chat.smalltalk.default": (
        "Happy to help! Whenever you want, tell me which operation to run on your layers and I'll propose the code."
    ),
    "dock.button.edit": "{edit} Edit",
    "dock.button.run": "{run} Run",
    "dock.button.copy": "{copy} Copy",
    "dock.button.dry_run": "{check} Dry-Run",
    "dock.button.undo": "{undo} Undo",
    "dock.button.run_qgis": "{run} Run in QGIS",
    "dock.chat.code_badge": "Read-only · Layer in memory",
    "dock.copy.done": "Code copied to clipboard.",
    "dock.dryrun.title": "Dry-Run",
    "dock.dryrun.ok": "{ok} Dry-Run OK: {lines} lines and {statements} valid statements. Nothing was executed.",
    "dock.dryrun.failed": "The Dry-Run found a problem:\n{message}",
    "dock.dryrun.issues": "Issues against your QGIS:",
    "dock.chat.verified": "Verified against your QGIS",
    "dock.chat.warnings": "{count} QGIS warning(s)",
    "dock.button.more": "{more}",
    "dock.memory.tooltip": "{memory} Memory: save to project or clear",
    "dock.view.menu": "View {menu}",
    "dock.view.tooltip": "Show project context or results console",
    "dock.console.menu": "{more}",
    "dock.console.menu_tooltip": "Console: copy or clear",
    "dock.clarify.prompt": "Quick answer (or type it below):",
    "dock.clarify.answer": "{ok} Answer",
    "dock.clarify.generate_anyway": "Generate anyway",
    "dock.clarify.cancel": "{close} Cancel",
    "dock.clarify.status": "AXO needs one detail to give you useful code.",
    "dock.clarify.need_answer": "Pick an option, type your answer below or click «Generate anyway».",
    "dock.clarify.answer_placeholder": "Type your answer…",
    "dock.clarify.empty": "Type or pick an answer.",
    "dock.clarify.ack": "Clarification",
    "dock.undo.title": "Undo",
    "dock.undo.none": "There are no new layers to undo.",
    "dock.undo.done": "Removed {count} layer(s) created by the last run.",
    "llm.repair.header": "Your QGIS rejected parts of this code. Return ONLY the corrected code, using only classes, methods and algorithm ids that exist in QGIS (listed below).",
    "llm.repair.issue": "- Line {line}: {message}",
    "llm.repair.suggestion": " Suggestion: {suggestion}.",
    # --------------------------------------------------------- Settings
    "settings.title": "{settings} Settings — GeoAI",
    "settings.tab.connection": "Connection",
    "settings.tab.appearance": "Appearance",
    "settings.appearance.group": "Theme and personality",
    "settings.group.api": "OpenAI-compatible API",
    "settings.api.key": "API Key",
    "settings.api.endpoint": "Endpoint",
    "settings.api.model": "Model",
    "settings.api.detect": "{refresh} Detect available models",
    "settings.api.test": "{check} Test connection",
    "settings.api.install": "{refresh} Install / repair openai dependency",
    "settings.api.testing": "Testing…",
    "settings.api.querying": "Querying models…",
    "settings.dep.installed": "openai dependency: <b>installed</b> {ok}",
    "settings.dep.missing": "openai dependency: <b>not installed</b> {fail}",
    "settings.appearance.theme": "Theme",
    "settings.appearance.personality": "Assistant personality",
    "settings.appearance.language": "Interface language",
    "settings.appearance.icons": "Show icons in the interface",
    "settings.custom.group": "Custom profile",
    "settings.custom.suffix": "Tone",
    "settings.custom.suffix_placeholder": "Explanation tone, never the code",
    "settings.custom.success": "Success",
    "settings.custom.success_placeholder": "One success message per line",
    "settings.custom.error": "Error",
    "settings.custom.error_placeholder": "One error message per line",
    "settings.axo.group": "{axo} AXO mascot",
    "settings.axo.show": "Show AXO",
    "settings.axo.choose": "{axo} Choose AXO icon folder",
    "settings.axo.help": "How do I prepare my folder?",
    "settings.axo.help_url": "README.md#axo",
    "settings.welcome": "Show welcome dialog",
    "settings.save": "{save} Save",
    "settings.cancel": "{close} Cancel",
    "settings.models.empty.title": "Models",
    "settings.models.empty.text": "The provider returned no available models.",
    "settings.models.choose.title": "Available models",
    "settings.models.choose.label": "Choose a model to generate PyQGIS:",
    "settings.models.failed.title": "Could not list models",
    "settings.missing_openai.title": "openai missing",
    "settings.missing_openai.text": ("The openai library is not installed.\nInstall it now in QGIS's Python?"),
    "settings.retired.title": "Retired model",
    "settings.retired.question": "Do you want to check the available models now?",
    "settings.test.title": "Connection test",
    "settings.test.ok": "{ok} Connection successful",
    "settings.icons.dialog": "AXO icon folder",
    "settings.icons.incomplete.title": "Incomplete icons",
    "settings.icons.incomplete.text": (
        "Missing files (or their SVG equivalents):\n{missing}\n\nUse this folder with fallbacks for the missing states?"
    ),
    # ------------------------------------------------------------ Welcome
    "welcome.title": "Hey, GeoAI is here! {welcome}",
    "welcome.question": "> What do you want to do today?",
    "welcome.go": "Let's go! {send}",
    "welcome.settings": "{settings} Settings first",
    "welcome.no": "Not today, thanks",
    "welcome.never": "Don't show this greeting again",
    # -------------------------------------------------------------- AXO
    "axo.state.idle": "AXO resting",
    "axo.state.thinking": "AXO is thinking",
    "axo.state.success": "AXO is happy",
    "axo.state.error": "AXO is worried",
    "axo.state.welcome": "AXO welcomes you",
    "axo.state.happy": "AXO is overjoyed",
    "axo.state.sad": "AXO is sad",
    "axo.state.sleepy": "AXO is sleepy",
    "axo.state.surprised": "AXO is surprised",
    "axo.state.angry": "AXO is angry",
    "axo.tooltip": "{axo} AXO · {state}",
    # ----------------------------------------------------------- Plugin
    "plugin.dependency.title": "Required dependency",
    "plugin.dependency.text": "GeoAI needs the <b>openai</b> library to reach the model.",
    "plugin.dependency.info": (
        "Install it now in QGIS's Python? It installs into your user folder, "
        "does not modify the repository and never stores your API key."
    ),
    "plugin.dependency.detail": "Manual command:",
    "plugin.legal.title": "Legal notice",
    "plugin.legal.text": (
        "AI can generate incorrect or dangerous code. Always review the code. "
        "You are responsible for running it and for your data.\n\n"
        "La IA puede generar código incorrecto. Revísalo siempre.\n\nDo you accept?"
    ),
    # ------------------------------------------------------------ Errors
    "error.api_key": "Set an API key in Settings.",
    "error.missing_openai": (
        "The openai dependency is missing. Open Settings and click «Install / repair openai dependency»."
    ),
    "error.empty_instruction": "Write an instruction before continuing.",
    "error.empty_response": "The model returned an empty response.",
    "error.contact_model": "Could not reach the model",
    "error.test_failed": "Connection test failed",
    "error.list_models": "Could not list models",
    "error.410": (
        "{prefix}: model «{model}» was retired by the provider (HTTP 410). "
        "Open Settings and click «Detect available models»."
    ),
    "error.404": ("{prefix}: model «{model}» was not found (HTTP 404). Detect available models or check the endpoint."),
    "error.401": "{prefix}: invalid API key or missing permissions (HTTP {status}).",
    "error.429": "{prefix}: rate limit reached or credits exhausted (HTTP 429).",
    "error.invalid_request": (
        "{prefix}: the request was rejected (HTTP {status}). Check that model "
        "«{model}» exists and that the endpoint ends with /v1."
    ),
    "error.timeout": (
        "{prefix}: the model took too long to answer. Check your connection or try "
        "again; you can also pick a faster model in Settings."
    ),
    "error.connection": (
        "{prefix}: could not connect to the server. Check the endpoint (it must "
        "start with https:// and end with /v1) and your internet connection. "
        "If you work offline, see README for manual openai installation."
    ),
    "error.endpoint": ("Invalid endpoint: «{endpoint}». It must be a URL such as https://integrate.api.nvidia.com/v1."),
    "error.generic": "{prefix}: {message}",
    # ----------------------------------------------------------- Presets
    "preset.buffer": "A 500 m buffer",
    "preset.buffer.prompt": "Create a 500 m buffer on the active layer and add the result to the project.",
    "preset.dissolve": "Dissolve the active layer",
    "preset.dissolve.prompt": "Dissolve all geometries of the active layer and add the result to the project.",
    "preset.zonal": "Zonal statistics",
    "preset.zonal.prompt": ("Compute zonal statistics with the available layers and add the result to the project."),
    "preset.filter": "Filter by attribute",
    "preset.filter.prompt": "Filter the active layer by a relevant attribute and show the result.",
    "preset.areas": "Areas and distances",
    "preset.areas.prompt": "Compute areas and distances in a suitable metric CRS for the active layer.",
    "preset.reproject": "Reproject to EPSG:4326",
    "preset.reproject.prompt": "Reproject the active layer to EPSG:4326 and add the result to the project.",
    "preset.imprimir": "Print map",
    "preset.imprimir.prompt": "Create a map layout with the active layer and export as PDF. Use QgsLayoutExporter.exportToPdf() with QgsLayoutItemMap and QgsLayoutItemLabel.",
    "preset.custom": "Write my own prompt",
    "preset.custom.prompt": "",
    # ------------------------------------------- Code card states & menus
    "dock.chat.state.generating": "{refresh} Generating…",
    "dock.chat.state.ready": "> Code ready",
    "dock.chat.state.dryrun_ok": "{ok} Dry-Run OK",
    "dock.chat.state.dryrun_warn": "{warn} {count} warning(s)",
    "dock.chat.state.executing": "{run} Running…",
    "dock.chat.state.executed": "{ok} Executed · {count} new layer(s)",
    "dock.chat.state.error": "{fail} Error",
    "dock.chat.state.undone": "{undo} Undone",
    "dock.button.new_query": "{add} New query",
    "dock.button.retry": "{refresh} Retry with this error",
    "dock.button.edit_code": "{edit} Edit code",
    "dock.button.edit_prompt": "{edit} Edit prompt",
    "dock.button.export": "{save} Export .py",
    "dock.badge.readonly": "Read-only",
    "dock.badge.editable": "{edit} Editable",
    "dock.editor.copy": "{copy} Copy",
    "dock.editor.select_all": "Select all",
    "dock.editor.dry_run": "{check} Dry-run selection",
    "dock.editor.run": "{run} Run code",
    "dock.button.more_tooltip": "More actions: edit, copy, dry-run, run, undo, console and history",
    "dock.undo.tooltip": "Undo (removes {count} created layer(s))",
    "dock.console.action_tooltip": "Show or hide the results console",
    "dock.chat.export.title": "Export code",
    "dock.chat.export.filter": "Python script (*.py)",
    "dock.chat.export.done": "Code exported to {path}",
    "dock.chat.export.failed": "Could not export the code: {error}",
    # ------------------------------------------------- Clarify (agent)
    "dock.clarify.header_hint": "{header}",
    "dock.clarify.multiple_hint": "You can pick several options or type your own.",
    "dock.clarify.choose_or_type": "Pick one or more options, type your answer or click «Generate anyway».",
    "dock.clarify.no_options": "Type your answer below.",
    "dock.clarify.confirm_selection": "{check} Confirm selection",
    # ------------------------------------------------------- Runtime hints
    "error.runtime.hint": "Possible cause: {hint}",
    "llm.repair.environment": "Verified environment: QGIS {version}. Algorithm ids available in this installation: {algorithms}",
    "llm.clarify.followup": "Answers to your clarifying questions:\n{answers}\nNow generate the code with these details.",
}
