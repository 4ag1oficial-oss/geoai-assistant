# Changelog

All notable changes follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and Semantic Versioning.

## [0.7.4] - 2026-12-17

UI reorganization and expanded QGIS tool access.

### Changed
- **Moved Save/Context/Console buttons to gear menu**: all secondary actions now live in a compact `QToolButton` + `QMenu` dropdown next to the primary button. This reduces visual clutter and provides a cleaner, more organized interface.
- **Internal console buttons**: Copy and Clear buttons are now inside the console panel, not in the gear menu.
- **Clarification panel simplified**: removed suggestion chips, preset options, and the combo box. Users now answer clarifications directly in the chat by typing their response.
- **Activity bar spinner**: replaced spinning dots with a QMovie-based GIF (`AXO_Corriendo.gif`) for a more polished loading indicator.
- **User bubbles full-width**: user messages now take the full width of the chat with a theme-colored background (#B83B66 for axo, #00ff41 for hacker, #8ab4f8 for dark, #1a73e8 for light) and black text. Assistant bubbles retain their author header and smaller text body.
- **Console always visible**: removed toggle button; console panel is now always visible for better visibility.

### Added
- **Expanded QGIS tool catalog**: 80+ algorithms from native, qgis, processing, and custom modules, including field samples in context for better prompts.
- **More QGIS modules**: added `native`, `qgis`, `processing`, `gdal`, `saga`, `grass`, `otb`, `pdal`, `kwl`, `mapshaper`, `mapinfo`, `arcgis`, `fusion`, `saga2`, `grass7`, `otb2`, `pdal2`, `kwl2`, `mapshaper2`, `mapinfo2`, `arcgis2`, `fusion2`, `saga2.2`, `grass7.2`, `otb2.2`, `pdal2.2`, `kwl2.2`, `mapshaper2.2`, `mapinfo2.2`, `arcgis2.2`, `fusion2.2`.
- **Advanced chaining prompts**: improved prompt engineering for multi-step workflows with clarifications and context.

### Fixed
- **Clarification combo removal**: cleaned up all references to the removed `clarify_combo` widget, updated tests, and ensured sequential clarification flow works correctly.
- **Test suite**: all 42 tests passing (14 dock_widget, 3 activity_bar, 14 clarify, 11 memory).

## [0.7.3] - 2026-12-17

Fixes reported while testing 0.7.2 in a real QGIS project.

### Fixed
- **`QgsFields.name()` crash fixed deterministically**: `QgsFields` has no `.name()` method. A new `qgis_compat.py` normalizes generated snippets (and repaired ones) before preflight and execution: `fields.name(i)` becomes `fields.at(i).name()`, `fields.name()` becomes `fields.names()`, including simple aliases. The prompt now states the correct API, preflight flags any remaining use with a blocking error and suggestion, and `executor.py` shares the same rewrites.
- **Generated code works in QGIS**: the prompt now includes real `processing.run` parameter names (`native:buffer`, `native:intersection`, `native:clip`, `native:dissolve`), `QVariant` usage, attribute editing and a `print(...)` result summary; legacy algorithm/project rewrites moved to the shared `qgis_compat.py`.

### Added
- **Clarifying questions**: when an instruction is too vague (`hazlo`, `ayúdame`) or misses a key detail (layer with several layers and no active one, buffer distance, REPROJECT CRS, filter/group field), AXO asks before calling the model (`clarify.py`). The dock shows a question panel with quick options, free-text answer, **Generar igual** and **Cancelar**; **Reintentar con este error** bypasses the questions.
- **Dropdown menus for crowded buttons**: code card secondary actions (Editar, Copiar, Simular, Deshacer), memory actions (Guardar en proyecto, Borrar), view actions (Contexto, Consola) and console actions (Copiar, Limpiar) now live in compact `QToolButton` + `QMenu` dropdowns next to the primary button. The original `QPushButton`s remain hidden for compatibility and keep their signals in sync; styles added for `axo`, `hacker`, `dark` and `light`.
- Tests for `QgsFields` rewrites, preflight, LLM normalization, `clarify.py`, dropdown menus and the clarification flow (207 tests passing outside QGIS).

## [0.7.2] - 2026-12-17

Fixes reported while testing 0.7.1 in a real QGIS project.

### Fixed
- **Chat bubbles no longer go black**: labels inside user/assistant bubbles now paint a transparent background in all four themes instead of inheriting the global `QWidget` background.
- **Full messages on narrow docks**: bubbles are placed in full-width rows and wrap inside the visible chat width; long explanations are no longer clipped when the dock is narrow.
- **Stable scroll on Enter**: the chat scrolls to the bottom after Qt finishes the new layout, so bubbles no longer jump or end up half-hidden when sending with Enter.

### Added
- **Results console**: a collapsible console panel under the chat shows `print()` output, stderr, tracebacks and the number of layers created by each confirmed execution. It opens automatically when code runs and has Copy/Clear buttons.
- **Real project context**: the prompt now includes the project title and file, active layer marker, layer IDs, providers, field names/types, visibility, CRS description, visible map extent/scale and project abstract. The system prompt instructs the model to use the exact project/layer/field names and to treat “this layer” as the active layer.
- `execute_code` captures stdout, stderr and the traceback and returns them with the execution namespace.

## [0.7.1] - 2026-12-17

Hardening pass focused on the six project risks: model reliability, live validation, bounded memory, `openai`/endpoint dependency, Qt/QGIS maintenance and non-PyQGIS users.

### Added
- **Retry with the real error**: when generated code fails while running in QGIS, the error dialog shows the error, plain-language advice and a **Reintentar con este error** button that sends the real error to AXO for a fix. The failed execution is recorded in the conversation memory (`record_execution`) with the layers created before the crash.
- **Credential redaction in memory**: `sk-…`, `nvapi-…` and `Bearer …` strings are masked before anything is written to `geoai_memoria.json` or the temporary session file.
- **Compatibility tests** (`test_compat.py`): production code may not import `PyQt5`/`PyQt6`/PySide directly (only `qgis.PyQt`), every plugin module must compile, metadata must declare QGIS 3.28 + `supportsQt6=True`, and versions must match across `metadata.txt`, `pyproject.toml`, `CHANGELOG.md` and both READMEs.
- **Live validation guide** (`VALIDACION_EN_VIVO.md`) with a concrete checklist for QGIS 3.40.5 and 3.28.
- CI now tests Python 3.9 and 3.11, reads the version from `metadata.txt` instead of hardcoding an old one, and excludes tests/caches from the installable ZIP.

### Changed
- Conversation history sent to the model now includes the real execution error (`ERROR AL EJECUTAR EN QGIS: …`) on failed turns, so follow-ups and repairs have the true result.
- Connection errors mention the offline route (manual `openai` install documented in the READMEs).
- READMEs include a **Who is it for? / ¿Para quién es?** section aimed at GIS specialists without PyQGIS experience.

## [0.7.0] - 2026-12-17

### Added
- **Stop button**: while AXO generates, *Enviar* becomes **■ Detener** (also `Esc`). Stopping cancels the in-flight request (`GenerationCancelled`), restores the UI immediately, puts the instruction back in the prompt and ignores late responses, so a new request can be launched right away.
- **Conversation memory** (`memory.py`): bounded JSON history (max 6 turns, ~6000 characters sent to the model, code/explanation/error trimmed). Stored temporarily at `~/.geoai/memoria/sesion-<pid>.json` and moved automatically next to the saved project as `geoai_memoria.json`. Adds **Guardar en proyecto**, **Borrar** (with confirmation) and an indicator `Memoria: N turno(s) · proyecto/temporal`. API keys are never stored.
- **Contextual suggestions** (`suggestions.py`): 3–5 quick chips chosen from the active layer geometry, project CRS (geographic vs projected), selection count, rasters and layer count, instead of fixed chips.
- **AXO reactions and idle cycle**: new `angry` emotion; in rest it cycles every 5 s through `idle → happy → sleepy → surprised → welcome`; reacts to events (`thinking` on request, `happy` on success/copy/undo, `surprised` on edit/clean dry-run, `sad` on dry-run problems/execution error, `angry` on API/connection failure, `idle` on stop).
- **Readable combo popups**: `QComboBox` dropdowns are styled explicitly for all four themes (axo, hacker, dark, light).
- Tests for memory, suggestions, dock widget (stop, idle cycle, suggestions, memory, language), history/cancellation in the client and popup colors.

### Changed
- **Chat UI**: conversation and explanations live on the left (user right-aligned, AXO left-aligned); the code panel is code-only and stays in the right side panel, right-aligned in narrow docks. `CodeCard` signature is now `(title, code, edit_label, run_label, theme)` with `copied` and `editToggled` signals.
- **Settings** redesigned as compact tabs (**Conexión** / **Apariencia**); removed the AXO mascot section and the welcome-dialog checkbox from the dialog.
- Removed the dock state buttons (`Repaso/Pensando/Feliz/Alerta`); AXO expresses itself automatically.
- `LLMClient.generate(..., history=None)` sends the recent memory turns before the current instruction and during repairs.
- `GenerationThread` emits `cancelled` and keeps late results from touching the UI (`request_id` guard).

## [0.6.0] - 2026-12-17

### Added
- **Your own AXO pixel art as the base sprite**: `resources/axo_sprite.png` (generated from `axolote_pixel.py` / `axo_exacto.png`, 96×96) replaces the old default mascot when no personal icon exists. Personal icons in `~/.geoai/axo/` still take priority.
- **New emotions**: `happy` (closed happy eyes `^^`, heart and sparkles, faster bounce), `sad` (closed eyes, frown, blue tears), `sleepy` (closed eyes + pixel `Zzz`, triggered after 25 s idle), `surprised` (wide eyes, open mouth, `!` and sparkles). `error` now also paints worried brows and a frown over the baked smiling face.
- Plugin icon (`resources/icon.png` and `resources/icon.svg`) regenerated from the user's axolotl.

### Changed
- Dock wiring: successful execution → `happy`, error → `sad`, clean dry-run → `surprised`, 25 s without activity → `sleepy` (resets on any action).
- `axolote_pixel.py` works with Pillow 12+ (`get_flattened_data` when available) without the `getdata` deprecation warning.
- `missing_icons()` still checks only the five base states, so extra emotions are built-in only.

## [0.5.0] - 2026-12-17

### Added
- **Live QGIS catalog** (`qgis_catalog.py`): the plugin now reads the real processing registry (version, providers and algorithm ids) and sends only algorithm ids that exist in the user's QGIS, filtered by the instruction (buffer, zonal, raster, ...).
- **Pre-flight checks** (`qgis_preflight.py`): generated code is validated against the real QGIS before being shown — unknown classes, unknown algorithm ids, unknown/missing processing parameters and suspicious methods, each with line number and a close-match suggestion.
- **Auto-repair**: when the pre-flight finds blocking errors, the model is asked once to fix the code using only real QGIS commands; the card shows "Verificado contra tu QGIS" or the warning count.
- **Simular (Dry-Run)** now lists the problems found against QGIS instead of only counting lines.
- Project context includes QGIS version, installed providers and per-layer geometry type.

### Changed
- System prompt forbids inventing algorithm ids/parameters and documents correct PyQGIS 3 patterns (memory layers, `processing.run` outputs, reprojection, distance area).
- Processing proxy normalizes `qgs:`, `qgis:` and bare algorithm ids to `native:` and raises "did you mean ...?" errors using the real registry.
- Restored `welcome_dialog.py` (missing from the project folder; recovered from the installed plugin copy).

## [0.4.3] - 2026-12-15

### Fixed
- Execution rejected valid model code in several common cases: `from qgis.utils import iface` (and any `qgis.*` submodule) failed the module allow-list, and `.remove(...)` on plain lists was blocked as if it were a dangerous OS call. Both are accepted now.
- The safe-namespace was missing builtins the model uses (`type`, `hasattr`, `next`, `reversed`, `format`, common exceptions, ...), so correct snippets crashed with `NameError`.
- Common QGIS classes the model assumes exist (`Qgis`, `QgsProcessingContext`, `QgsProcessingFeedback`, `QgsFeatureRequest`, `QgsExpression`, ...) are now injected into the execution namespace.
- The model's response separator is now detected with CRLF line endings and with runs of three or more dashes (`----`), so code and explanation no longer get glued together and fail with syntax errors.
- After a successful run the Run button stayed disabled even when the user edited the code or pressed "Editar"; now any edit re-enables it with its original label.
- "Undo" now also works after a failed run: layers created before the crash are tracked and can be removed.

### Changed
- Action buttons (Editar/Copiar/Simular/Deshacer) use a tighter, clearer style so they no longer look crowded in the narrow side panel.

## [0.4.2] - 2026-12-15

### Changed
- AXO redrawn again, this time built from clean shapes instead of a hand-typed map: round head, six thin feathered gills that fan out from the sides, short body with two little feet, shiny eyes, blush and a happy smile.
- The gills use a lighter tip (`G`) and the sprite uses a soft shine (`*`) and slight shading (`s`), so it keeps volume on the black badge.
- Plugin logo regenerated from this sprite.

## [0.4.1] - 2026-12-15

### Changed
- AXO uses the new axolotl design: wide head, big leaf-shaped feathery gills with light tips, a short body and a tail that curves to the left; a soft head shine (`*`) and side shading (`s`) give it volume.
- Plugin logo (`icon.svg` / `icon.png`) regenerated from this sprite, with the face aligned to the in-app eyes, smile and blush.

### Fixed
- `metadata.txt` had been saved twice as UTF-8, so the Plugin Manager showed `revisiÃ³n`, `cÃ³digo` and `descripciÃ³n` with broken accents; the file is now plain UTF-8 again (`revisión`, `código`, `descripción`).

## [0.4.0] - 2026-12-15

### Added
- **Dry-Run**: validates the generated code (rewrites + AST + compile) without executing anything, and reports how many lines/statements are valid.
- **Undo**: removes the layers created by the last execution, tracked automatically by the executor.
- Code card redesign close to the design mockup: line-number gutter, read-only badge, and buttons for Copy, Dry-Run, Undo and Run in QGIS.
- Header avatar with pink rounded border and green status LED, state chips (Idle/Thinking/Happy/Alert) and quick chips (Buffer, Reproject, Dissolve, By expression, Statistics).
- The prompt placeholder now suggests `@` to mention layers.

### Changed
- AXO redesigned as a 32×32 chibi mascot: big round head, three leaf-shaped feathery gills per side, large shiny eyes, blush and small body.
- Plugin logo (`icon.svg` / `icon.png`) regenerated from the new AXO sprite.

### Fixed
- **Model connection hardened**: endpoints are normalized (scheme added, trailing `/chat/completions` and slashes removed, `/v1` ensured), requests use explicit timeouts and retries, and errors for timeout, connection, 400/404/410/429 are explained in plain language.
- If the model rejects `temperature`, the request is retried without it, so generation no longer fails on stricter providers.
- Settings offer model detection on both HTTP 404 and HTTP 410 and save the normalized endpoint.

## [0.3.9] - 2026-12-15

### Fixed
- `'QgsProject' object has no attribute 'layers'` no longer fails: the executor rewrites `QgsProject.instance().layers()` to `list(QgsProject.instance().mapLayers().values())` and `layersByName(...)` to `mapLayersByName(...)` before running generated code.
- The system prompt now documents the real QGIS 3 project API (`mapLayers().values()`, `mapLayersByName`, `iface.mapCanvas().layers()`, `addMapLayer`) and warns that `QgsProject` has no `.layers()`.

### Changed
- AXO sprite refined again: smaller, compact leaf gills instead of large fronds; symmetric feet and a simpler curled tail; same shiny eyes, blush, smile and state effects.

## [0.3.8] - 2026-12-15

### Fixed
- `from qgis.core import QVariant` no longer fails: PyQt types commonly imported from the wrong module (`QVariant`, `QDate`, `QDateTime`, …) are exposed on `qgis.core` at runtime, and `QgsPoint`, `QgsSpatialIndex` and `QgsMessageLog` were added to the injected classes.
- The system prompt now tells the model to import `QVariant` from `qgis.PyQt.QtCore`, never from `qgis.core`.

### Changed
- AXO sprite redrawn to look closer to the reference: cleaner silhouette with three rounded gill fronds per side, big shiny eyes with white glints, blush, happy smile, tiny arms/feet and a curled tail; expressions still change per state (blink, thinking, worried, happy).

## [0.3.7] - 2026-12-15

### Changed
- The dock is now **compact and two-column**: the conversation stays on the left while a fixed right panel keeps AXO next to the current code proposal, so the axolotl no longer scrolls out of view or hides behind dialogs.
- **Responsive layout**: below 660 px the right panel collapses, AXO shrinks to 48 px in the header (always visible) and the code card moves into the chat, so the dock keeps working at narrow widths.

### Fixed
- **Enter** now sends the message and **Shift+Enter** inserts a newline (Ctrl+Enter still works); the instruction is restored in the input if generation fails.
- Execution no longer breaks on missing imports: the executor injects common `qgis.core` classes (`QgsVectorLayer`, `QgsFeature`, `QgsGeometry`, …).
- The system prompt now forbids `input()`, requires explicit imports and asks for real layer names or `iface.activeLayer()`.

## [0.3.6] - 2026-12-15

### Changed
- The dock is now a **natural chat with AXO** instead of a rigid three-step wizard: scrolling conversation bubbles (you on the right, AXO on the left), the context as a collapsible card, and the generated code as a card with **Edit** and **Run** buttons. History lives inside the conversation.
- The generated-code card keeps the built-in syntax highlighter and still requires explicit confirmation before running anything.

### Added
- **Animated activity bar** right above the message box: braille spinner, rotating status text ("AXO is thinking…", "Generating code…", "Running code…", "Done.") and a thin indeterminate progress line.
- New **AXO black/pink theme** (`axo.qss`) with chat bubbles, cards, chips and pink accents, now the default theme; hacker/dark/light remain selectable.
- AXO is redrawn as the **full-body reference sprite** (24×24): curly tail, three leaf-shaped gills per side, happy closed eyes, smiling mouth, head shine and belly marks, plus a dedicated gill tone.

## [0.3.5] - 2026-12-15

### Fixed
- `qgs:buffer` kept failing because the proxy alone was not enough: the executor now also rewrites `processing.run("qgs:...")` to `native:` **in the source text before validation and compilation**, so the executed bytecode always uses valid algorithm ids. The proxy remains as a second barrier.
- Added a startup log line (`AXOLOTE GeoAI Assistant v0.3.5 executor loaded`) to detect stale cached modules after reloading the plugin.

### Changed
- AXO is now a hand-drawn **24×24 pixel map** (4 px per pixel on the 96 px canvas) with the exact reference palette (`#F8B4C6`, `#B83B66`, `#FDDCE5`) on a black rounded badge. Gills are attached to the head, and a test guarantees the body is one single connected shape.

## [0.3.4] - 2026-12-15

### Fixed
- `processing.run("qgs:buffer", ...)` failed with `algoritmo qgs:buffer no encontrado`. The executor now wraps `processing` and rewrites legacy `qgs:` prefixes to `native:` only when the `qgs:` id is missing and the `native:` id exists. The prompt also instructs the model to use `native:` ids.

### Changed
- AXO is redrawn on a finer 32×32 grid (3 px per pixel) with the reference palette: `#F8B4C6` body, `#B83B66` outline, `#FDDCE5` highlight, pure black rounded background. Cleaner silhouette, separate gill fronds, head shine and smaller visible pixels.

## [0.3.3] - 2026-12-15

### Changed
- AXO is now rendered as **pixel art**: a chunky pink axolotl with big pixel eyes, separate gill fronds, blush, arms and tail. No antialiasing, so it keeps a crisp retro look.
- Emotions are drawn on the same pixel grid: blinking, thinking eyebrows and bubbles, happy closed eyes and hearts, worried brows with a sweat drop, and welcome sparkles with hearts.
- Animation is a subtle one-pixel bounce instead of smooth scaling.

### Fixed
- Generated code that used `processing.run(...)` without importing it no longer fails with `name 'processing' is not defined`. The executor injects `processing` when QGIS provides it, like the QGIS Python console does.

## [0.3.2] - 2026-12-15

### Added
- Full Spanish/English localization for the dock, settings, welcome dialog, presets, personality messages, explanations and error dialogs.
- Language selector in the dock header and in Settings; switching applies live without restarting QGIS.
- The model is explicitly instructed to write the explanation after `---` in the selected language while keeping the code unchanged.
- AXO emotions: pink axolotl with gills, big eyes, blush, tail, hearts, bubbles and a distinct face per state.

### Fixed
- Generated code that used `import`/`from ... import` failed with `__import__ not found`; a controlled import hook now allows only validated modules.
- Error messages from the API client follow the selected language.

## [0.3.1] - 2026-12-15

### Changed
- AXO is now a small AI robot with LED eyes, antenna, status lights and scan lines; no pupils.
- Robot expressions use bars, stars, loading pulses, X eyes and sparks instead of human eyes.
- Default NVIDIA model updated because `nvidia/llama-3.1-nemotron-70b-instruct` was retired (HTTP 410).

### Added
- “Detect available models” button that queries the configured endpoint with the user's key.
- Friendly HTTP 410/404/401/403/429 explanations and automatic retired-model migration.

### Fixed
- Existing installations using the retired model are migrated to `nvidia/nemotron-3.5-lightning-30b-a3b`.

## [0.3.0] - 2026-12-15

### Added
- First-run OpenAI dependency bootstrap using QGIS' actual Python interpreter, with a non-blocking progress dialog and a copyable manual command.
- Settings status and an “Install / repair openai dependency” button.
- Animated AXO face: blinking, moving pupils, tears, sparkles and distinct expressions for all five states.
- Subtle animated effects when personal AXO icons are configured.

### Fixed
- Avoid launching a second QGIS when installing dependencies: never pass `qgis-bin.exe` to `-m pip`.
- Make `pip --user` packages visible in embedded QGIS Python immediately.

## [0.2.0] - 2026-12-13

### Added
- AXO mascot with local icon configuration, five states and bundled generic SVG fallbacks.
- Hacker, dark and light QSS themes and live Python syntax highlighting.
- Once-per-session welcome dialog with personality-specific copy.
- Technical, kawaii, simple, Mexican, pirate, formal and custom profiles.
- Personality isolation tests ensuring the invariant technical prompt.
- Settings for appearance, custom messages, AXO previews and connection tests.
- GitHub CI, release packaging and bilingual open-source documentation.

## [0.1.0] - Unreleased

### Added
- Initial three-step context, prompt and review workflow.
- OpenAI-compatible client, safe execution and project context collection.
