# AXOLOTE_GeoAI Assistant

[🇬🇧 Read in English](README.md)

Plugin open source para QGIS que solicita código PyQGIS a una API compatible con OpenAI. **Siempre ves el código y confirmas explícitamente antes de ejecutarlo.** Usa NVIDIA NIM por defecto y permite OpenAI, Groq, Ollama u otro endpoint compatible.

## Funciones

- **Dock tipo chat**: la conversación y las explicaciones van a la izquierda (tú a la derecha, AXO a la izquierda) y el **panel de código** (solo código) queda a la derecha; en docks angostos el código se alinea a la derecha dentro del chat.
- **Botón Detener**: mientras AXO genera, *Enviar* se convierte en **■ Detener** (o pulsa `Esc`). Cancela la petición en curso, restaura la interfaz al instante, devuelve tu texto al cuadro de escritura e ignora respuestas tardías.
- **Preguntas de aclaración**: si la instrucción es muy vaga («hazlo», «ayúdame») o le falta un dato clave (qué capa, distancia del buffer, CRS de reproyección o campo del filtro), AXO pregunta antes de llamar al modelo. Respondes escribiendo la respuesta, eliges **Generar igual** o **Cancelar**.
- **Menús desplegables** `⋯`: las acciones secundarias de la tarjeta de código (Editar, Copiar, Simular, Deshacer), memoria (Guardar en proyecto, Borrar), vista (Contexto, Consola) y consola (Copiar, Limpiar) se agrupan en menús compactos junto al botón principal.
- **Respuestas con contexto real del proyecto**: el prompt incluye el título y archivo del proyecto, la capa activa, IDs de capas, campos, visibilidad, CRS, extensión y escala del mapa, para que AXO nombre tus capas y campos en vez de inventarlos.
- **Consola de resultados**: panel siempre visible con la salida de `print()`, errores, traceback y las capas creadas en cada ejecución confirmada.
- **Memoria de conversación** (`geoai_memoria.json`): historial JSON acotado (máx. 6 turnos, ~6000 caracteres) guardado temporalmente en `~/.geoai/memoria/` y movido junto al proyecto `.qgz` al guardarlo. Botones **Guardar en proyecto** y **Borrar** (con confirmación); nunca guarda la API key.
- **Interfaz y explicaciones en español o inglés**, con cambio en vivo desde el dock o Ajustes.
- **Mascota AXO**: ajolote rosa en pixel art sobre una cuadrícula de 32×32, con emociones automáticas en reposo (cada 5 s) y reacciones a peticiones, errores, copiar/editar/deshacer y detener.
- **Catálogo vivo de QGIS + validación pre-flight**: el código se revisa contra tu instalación real de QGIS, con una ronda de reparación automática ante errores bloqueantes.
- Llamadas API en segundo plano con `QThread`/`QThreadPool`, validación AST, whitelist de módulos, import controlado y namespace seguro.
- Temas **axo**, **hacker**, **dark** y **light**, con desplegables legibles y resaltado de sintaxis Python.
- Personalidades técnica, kawaii, simple, mexicana, pirata, formal y custom. Solo cambian mensajes y explicaciones, nunca el código.

## Requisitos e instalación

- QGIS 3.28 LTR o 3.34+ (Qt5/Qt6 mediante `qgis.PyQt`).
- Python 3.9+ y `openai>=1.0` en el entorno Python de QGIS.
- Instala `dist/geoai_assistant-0.7.4.zip` desde **Complementos → Administrar e instalar complementos → Instalar desde ZIP**, o copia `geoai_assistant/` a `python/plugins/` dentro de tu perfil QGIS.
- Activa **AXOLOTE_GeoAI Assistant** y pulsa su botón en la barra de herramientas.

### Si falta `openai` o no hay internet

La primera vez, si falta `openai`, el plugin ofrece instalarlo automáticamente sin bloquear QGIS y usando el `python.exe` real. También puedes usar **Ajustes → Conexión → Instalar / reparar dependencia openai**.

Si la instalación automática falla (equipo sin internet o red restringida), el diálogo muestra un comando manual copiable. Desde una terminal en una máquina con internet puedes descargar el wheel o instalar con `pip install --user openai` usando el mismo Python de QGIS y después copiar el paquete a tu `site-packages` de usuario. No ejecutes `sys.executable -m pip` en la consola de QGIS: `sys.executable` puede ser `qgis-bin.exe` y abrirá otra ventana de QGIS.

Si el proveedor retira un modelo (HTTP 410) o responde HTTP 404, abre **Ajustes → Conexión** y pulsa **Detectar modelos disponibles** para consultar el endpoint con tu clave y elegir uno vigente.

## Configuración y seguridad

Abre **⚙ Ajustes** e introduce API key, endpoint y modelo en la pestaña **Conexión**. Los temas y el idioma están en la pestaña **Apariencia**. Los valores iniciales son `https://integrate.api.nvidia.com/v1` y `nvidia/nemotron-3.5-lightning-30b-a3b`. La clave se guarda en QSettings, jamás en el repositorio ni en el JSON de memoria. **Probar conexión** pide un token y no escribe credenciales en archivos.

Generar no equivale a ejecutar. Revisa el código en el panel, edítalo si hace falta, pulsa **Ejecutar en QGIS** y confirma la advertencia. El ejecutor inyecta `QgsProject` y `processing` (cuando QGIS lo ofrece) y permite importar solo módulos de la lista blanca. La validación es una capa de seguridad, no un sandbox: ejecuta solo código que comprendas. Los errores se registran en `~/.qgis/geoai_assistant.log`, sin API keys.

### Fidelidad de comandos QGIS

El plugin lee tu instalación real de QGIS (versión, proveedores de processing y registro completo de algoritmos) y solo ofrece IDs que existen de verdad, filtrados por tu instrucción. El código se valida pre-flight contra tu QGIS — clases desconocidas, IDs de algoritmo, nombres de parámetros y parámetros obligatorios faltantes — y si algo no existe, el modelo recibe una ronda de reparación automática con los errores exactos. La tarjeta de código muestra **Verificado contra tu QGIS** (o el número de avisos) y **Simular** lista cada problema con línea y sugerencias. **Deshacer** quita las capas creadas en la última ejecución, incluso si falló a medias.

Si el código generado falla al ejecutarse, el diálogo muestra el error real de QGIS, un consejo en lenguaje llano y el botón **Reintentar con este error** para que AXO lo corrija. **Deshacer** quita las capas creadas antes del fallo.

Antes de ejecutar, AXO normaliza automáticamente errores frecuentes del modelo como `QgsFields.name()` (`fields.name(i)` → `fields.at(i).name()` y `fields.name()` → `fields.names()`) y prefijos de algoritmo antiguos (`qgs:` → `native:`). El prompt exige métodos reales de QGIS 3, parámetros válidos de `processing.run` y un `print(...)` final con el resumen.

## ¿Para quién es?

Este plugin es para **especialistas SIG que conocen sus capas y análisis pero no escriben PyQGIS**. Describes el resultado que quieres ("buffer de 500 m", "disolver la capa activa"), revisas el código y confirmas antes de ejecutarlo. **No** sustituye a la consola de Python de QGIS ni a desarrolladores que necesitan control total del código.

## Memoria

El plugin recuerda tus últimos turnos para que instrucciones de seguimiento como "ahora disuélvelo" funcionen. La memoria se guarda como JSON:

- Mientras el proyecto no tiene ruta guardada: archivo temporal `~/.geoai/memoria/sesion-<pid>.json`.
- Cuando guardas el proyecto (`.qgz`): se mueve automáticamente junto a él como `geoai_memoria.json`.
- Límites: 6 turnos, ~6000 caracteres enviados al modelo; código, explicaciones y errores largos se recortan.
- Usa **Borrar** para vaciarla (pide confirmación) o **Guardar en proyecto** para forzar el guardado junto al proyecto.
- Solo guarda instrucciones, código, explicaciones y resúmenes de error — nunca tu API key. Las cadenas con aspecto de credencial (`sk-…`, `nvapi-…`, `Bearer …`) se ocultan antes de escribir.
- Cuando el código falla al ejecutarse, el error real de QGIS queda asociado al turno y se le ofrece a AXO con **Reintentar con este error**.

## Validación

Antes de anunciar una versión estable, sigue la lista de [VALIDACION_EN_VIVO.md](VALIDACION_EN_VIVO.md) dentro de QGIS 3.28 LTR y 3.40.

## AXO

AXO es el ajolote rosa en pixel art de `resources/axo_sprite.png` (96×96, generado con `axolote_pixel.py`); el icono del plugin sale del mismo arte. Los iconos personales en `~/.geoai/axo/` (`%USERPROFILE%\.geoai\axo` en Windows) tienen prioridad sobre el sprite incluido y permanecen en tu equipo, ignorados por Git (`**/axo/`).

Estados: `idle`, `thinking`, `success`, `error`, `welcome` (base) más `happy`, `sad`, `sleepy`, `surprised` y `angry`. En reposo AXO cambia de emoción cada 5 segundos (`idle → happy → sleepy → surprised → welcome`). Reacciona a eventos: pedir código → `thinking`; ejecución correcta/copiar/deshacer → `happy`; editar o simulación correcta → `surprised`; problemas en simulación o error de ejecución → `sad`; fallo de conexión/API → `angry`; detener → `idle`.

Archivos base esperados (PNG o SVG, cualquier tamaño; se escalan conservando proporción): `idle.png`, `thinking.png`, `success.png`, `error.png`, `welcome.png`. Opcionales `kawaii.png`, `tech.png` y `mexican.png` sustituyen el estado base para esas personalidades. Si falta un archivo se usa el fallback de `resources/axo_fallback/`.

## Temas

Elige **axo**, **hacker**, **dark** o **light** en **Ajustes → Apariencia**. Los menús desplegables (`QComboBox`) se estilizan por tema para que siempre sean legibles. El cambio de tema se aplica en vivo al dock y a los diálogos nuevos.

## Personalidades

La personalidad cambia el saludo, los mensajes de espera/éxito/error y la explicación posterior a `---`. El system prompt técnico es invariante y prohíbe comentarios, bromas y nombres de variables personalizados por tono en el código.

Selecciona **Custom ✏️** en Ajustes para escribir un tono de explicación y un mensaje de éxito/error por línea. Se guarda como JSON en QSettings (`personality/custom_profile`). Campos vacíos usan valores seguros.

## Desarrollo y pruebas

```bash
python -m venv .venv
# activa .venv según tu sistema
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
pytest
```

Las pruebas unitarias usan stubs ligeros de QGIS y pytest-qt. La carga del plugin y la ejecución PyQGIS real también deben probarse dentro de QGIS. Consulta [CONTRIBUTING.md](CONTRIBUTING.md).

## Estructura y releases

El paquete QGIS es `geoai_assistant/` y `metadata.txt` permanece en su raíz dentro del ZIP instalable. CI ejecuta lint, formato y pytest en Ubuntu/Python 3.11 y construye el ZIP. Los tags `vX.Y.Z` generan releases.

## Licencia

GPL-2.0-or-later. No se distribuyen modelos de IA ni iconos personales.
