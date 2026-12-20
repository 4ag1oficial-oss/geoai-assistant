# Validación en vivo — AXOLOTE GeoAI Assistant

Esta lista se ejecuta **dentro de QGIS** antes de anunciar una versión como estable. No agrega funciones nuevas: solo comprueba que el flujo real funcione con capas de verdad.

## Entorno mínimo

- [ ] QGIS **3.40.x** (Qt5) y QGIS **3.28 LTR** (Qt5/Qt6 cuando aplique).
- [ ] Proyecto guardado como `.qgz` con al menos: un polígono, una línea, un punto y un ráster.
- [ ] API key válida configurada en **Ajustes → Conexión**.

## Lista de comprobación

### 1. Carga e interfaz
- [ ] El plugin aparece como **AXOLOTE_GeoAI Assistant 0.7.3** tras recargar complementos o reiniciar QGIS.
- [ ] El dock abre con chat a la izquierda, AXO y correcciones a la izquierda; el código ocupa el panel derecho (o se alinea a la derecha en dock angosto).
- [ ] Los desplegables de idioma, tema y personalidad se leen bien en los temas `axo`, `hacker`, `dark` y `light`.
- [ ] **Ajustes** abre en pestañas **Conexión** / **Apariencia**, sin la sección de mascota ni el check de bienvenida.

### 2. Sugerencias contextuales
- [ ] Capa activa de **polígono** + CRS proyectado: aparecen sugerencias de buffer/disolver/áreas.
- [ ] Capa activa de **línea** + CRS geográfico + ráster: aparecen buffer, disolver, reproyectar y filtrar (máximo 5 chips).
- [ ] Capa activa de **punto** con selección: el chip de filtrar se prioriza.
- [ ] Sin capa activa: se muestra "Selecciona una capa en QGIS para ver sugerencias" y no hay chips.

### 3. Generación y Detener
- [ ] Al pedir código, el botón cambia a **■ Detener** y AXO pasa a `thinking`.
- [ ] Pulsar **■ Detener** (o `Esc`) cancela la petición, restaura **Enviar**, devuelve el texto al prompt y AXO pasa a `idle`.
- [ ] Una respuesta tardía tras detener no crea burbuja ni tarjeta de código.
- [ ] Inmediatamente después de detener se puede lanzar otra petición.

### 4. Memoria
- [ ] Con proyecto guardado, el indicador muestra `Memoria: N turno(s) · proyecto` y se crea `geoai_memoria.json` junto al `.qgz`.
- [ ] Sin proyecto guardado, el indicador muestra `temporal` y el archivo vive en `%USERPROFILE%\.geoai\memoria\sesion-<pid>.json`.
- [ ] El JSON no contiene la API key; cadenas `sk-…`, `nvapi-…` o `Bearer …` aparecen como `[credencial oculta]`.
- [ ] **Borrar** pide confirmación y deja `Memoria: 0 turno(s)`.
- [ ] Al pasar de temporal a proyecto guardado, la memoria se mueve junto al `.qgz`.

### 5. Revisión, ejecución y corrección
- [ ] **Simular** no ejecuta nada y lista problemas con línea y sugerencia.
- [ ] **Ejecutar en QGIS** pide confirmación y ejecuta solo tras aceptar.
- [ ] Una ejecución correcta registra las capas creadas en el turno de memoria.
- [ ] Al forzar un error de ejecución (por ejemplo un nombre inexistente), el diálogo muestra el error real y el botón **Reintentar con este error**; al pulsarlo, AXO recibe el error y propone código corregido.
- [ ] **Deshacer** elimina las capas creadas por la última ejecución, incluso tras un fallo parcial.

### 6. Reacciones de AXO
- [ ] Petición → `thinking`; éxito/copiar/deshacer → `happy`; editar o simular correcto → `surprised`; problemas de simulación o error de ejecución → `sad`; fallo de API/conexión → `angry`; detener → `idle`.
- [ ] En reposo cambia de emoción cada 5 s (`idle → happy → sleepy → surprised → welcome`).

### 7. Burbujas, consola y contexto
- [ ] Al enviar con `Enter`, la burbuja nueva aparece completa, con fondo legible y sin saltos; el chat queda al final.
- [ ] Con el dock angosto, los mensajes largos se ajustan al ancho visible y no se cortan.
- [ ] La consola se abre al ejecutar, muestra `print()`, errores y traceback, y sus botones **Copiar** y **Limpiar** funcionan.
- [ ] El contexto muestra el nombre del proyecto, la capa activa marcada y los campos reales; una instrucción como «filtra esta capa» usa la capa activa.

### 8. Compatibilidad QgsFields, aclaraciones y menús (0.7.3)
- [ ] Un código con `fields = capa.fields()` y `fields.name(0)` aparece en el panel ya reescrito como `fields.at(0).name()`; **Simular** no marca error y la ejecución confirmada no lanza `AttributeError: 'QgsFields' object has no attribute 'name'`.
- [ ] «filtra esta capa» con campos reales muestra el panel de aclaración con los campos de la capa como opciones; **Responder** envía la aclaración al modelo.
- [ ] «haz un buffer» sin distancia pregunta la distancia; «hazlo» pregunta qué hacer; **Generar igual** llama al modelo sin aclarar y **Cancelar** cierra el panel.
- [ ] En la tarjeta de código, **Ejecutar en QGIS** es el botón principal y `⋯` agrupa Editar, Copiar, Simular y Deshacer.
- [ ] Memoria, vista (Contexto/Consola) y consola agrupan sus acciones en `⋯`/`Vista ▾`; los menús se leen bien en los 4 temas.
- [ ] **Reintentar con este error** no se detiene en preguntas de aclaración.

## Resultado ya verificado en QGIS 3.40.5 (2026-12-17)

Comprobado en vivo contra el proyecto abierto `mapa_siniestralidad_cdmx.qgz` (CRS EPSG:4326, capas de puntos, línea y ráster), sin modificar datos del usuario:

- Plugin recargado con `metadata.txt` en `version=0.7.2` y módulos `memory.py`, `suggestions.py` y `dock_widget.py` presentes.
- `collect_context` devolvió el título `Siniestralidad vial de usuarios vulnerables - CDMX`, el archivo `mapa_siniestralidad_cdmx.qgz`, la capa activa `Atropellos a peatones` y los campos reales (`colonia:String`, `alcaldia:String`, `tipo_de_ve:String`, etc.).
- Burbuja larga con el dock angosto: ancho dentro del área visible (520 px de 638 px), altura completa y `wordWrap` activo.
- Consola: se abre al ejecutar, captura `print('hola consola')` y muestra la salida; botones Copiar y Limpiar responden.
- Sugerencias reales para línea + EPSG:4326 + ráster: `buffer`, `dissolve`, `reproject`, `filter`.
- Dock instanciado en QGIS: `Enviar`, ciclo de emociones, botón **■ Detener**, restauración de `Enviar`/`idle`/prompt tras detener, y cambio de idioma `Send`/`Memory: 0 turn(s)` ↔ `Enviar`/`Memoria`.
- Indicador mostró `Memoria: 0 turno(s) · proyecto` al estar el proyecto guardado.

## Resultado verificado en QGIS 3.40.5 — 0.7.3 (2026-12-17)

Comprobado en vivo con el proyecto abierto de siniestralidad vial, sin llamar al modelo real, sin modificar capas del usuario y sin tocar `geoai_memoria.json`:

- `metadata.txt` desplegado en `version=0.7.3`; el módulo cargado apunta al perfil de plugins desplegado. El administrador de complementos puede seguir mostrando `0.7.2` en caché hasta reiniciar QGIS o recargar complementos.
- `normalize_generated_code("fields = layer.fields()\nname = fields.name(0)\nall_names = fields.name()")` produjo `fields.at(0).name()` y `fields.names()`.
- `preflight` marcó el código original como bloqueante con el mensaje de `QgsFields` y sugerencia.
- Ejecución confirmada sobre la capa real `Atropellos a peatones` (37 campos): `primero = 'no_folio'`, `todos` devolvió los 37 nombres, `print` capturado en consola. Sin `AttributeError`.
- Dock instanciado en QGIS: «hazlo» abrió el panel de aclaración con 5 opciones, **Responder** resolvió la opción elegida e inició la generación simulada; «filtra esta capa» preguntó por el campo con opciones reales (`fid`, `tipo`, `anio`, …); **Cancelar** limpió el panel y volvió a `> Listo.`
- Menús desplegables: `memory_menu_button`, `view_menu_button`, `console_menu_button` y `actions_button` de `CodeCard` tienen su `QMenu`; los botones originales quedaron ocultos.

### Pendiente en vivo

- Probar los presets con la API real de NVIDIA y revisar el código generado.
- Validar el botón **Reintentar con este error** tras un fallo real de ejecución (no forzado).
- Probar **Borrar** y **Guardar en proyecto** desde la interfaz, no solo en pruebas unitarias.
- Repetir la lista en **QGIS 3.28 LTR**.
