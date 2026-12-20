# 📦 Instalación — AXOLOTE GeoAI Assistant

> Plugin de QGIS para generar código PyQGIS con IA (OpenAI-compatible).
> Revisa y confirma el código antes de ejecutarlo.

---

## 🇲🇽 Español

### Requisitos previos

- **QGIS 3.28 LTR o 3.34+** (probado con QGIS 3.40.5)
- **Python 3.9+** dentro de QGIS
- **Conexión a internet** (para instalar `openai` y llamar a la API de IA)
- Una **clave de API** de un proveedor compatible con OpenAI (OpenAI, NVIDIA NIM, Groq, Ollama local, etc.)

### Paso 1: Descargar el plugin

Opción A — desde GitHub (recomendado):

1. Ve a https://github.com/4ag1oficial-oss/geoai-assistant
2. Haz clic en **Code → Download ZIP**
3. Descomprime el ZIP en una carpeta temporal

Opción B — clonar con Git:

```bash
git clone https://github.com/4ag1oficial-oss/geoai-assistant.git
```

### Paso 2: Instalar en QGIS

1. Abre QGIS
2. Ve a **Plugins → Administrar e instalar complementos**
3. Haz clic en **Instalar desde ZIP**
4. Selecciona el archivo `dist/geoai_assistant-0.7.4.zip` (o la carpeta `geoai_assistant/` si no usas el ZIP)
5. Activa el complemento **AXOLOTE_GeoAI Assistant**
6. Haz clic en su ícono en la barra de herramientas para abrir el dock

### Paso 3: Instalar dependencia `openai`

El plugin necesita el paquete Python `openai>=1.0` en el entorno de QGIS.

- En la mayoría de los casos, el plugin lo instalará automáticamente al primer uso.
- Si no, ve a **Settings → Connection → Install / repair openai dependency**.
- Si falla (sin internet), desde una terminal con el Python de QGIS:

```bash
# Ejemplo de ruta (ajusta según tu instalación de QGIS)
"C:\Program Files\QGIS 3.40.5\apps\Python312\python.exe" -m pip install --user openai>=1.0
```

> ⚠️ No uses `sys.executable -m pip` desde la consola de Python de QGIS; puede abrir otra ventana de QGIS.

### Paso 4: Configurar tu proveedor de IA

1. Abre el dock de **AXOLOTE_GeoAI Assistant**
2. Ve a la pestaña **⚙ Settings → Connection**
3. Configura:
   - **Endpoint**: ejemplo `https://integrate.api.nvidia.com/v1` (NVIDIA NIM) o `http://localhost:11434/v1` (Ollama local)
   - **Modelo**: ejemplo `nvidia/nemotron-3.5-lightning-30b-a3b` o `llama3.1`
   - **API Key**: tu clave (puedes dejarla vacía si usas Ollama local)
4. Haz clic en **Test connection**

### Paso 5: Usar el plugin

1. Escribe una instrucción en español o inglés (ej. "calcula el área de cada polígono en la capa activa")
2. Revisa el código PyQGIS generado en el panel derecho
3. Haz clic en **Generar / Ejecutar** solo cuando estés de acuerdo con el código

---

## 🇬🇧 English

### Requirements

- **QGIS 3.28 LTR or 3.34+** (tested with QGIS 3.40.5)
- **Python 3.9+** inside QGIS
- **Internet connection** (to install `openai` and call the AI API)
- An **API key** from an OpenAI-compatible provider (OpenAI, NVIDIA NIM, Groq, local Ollama, etc.)

### Step 1: Download the plugin

Option A — from GitHub (recommended):

1. Go to https://github.com/4ag1oficial-oss/geoai-assistant
2. Click **Code → Download ZIP**
3. Extract the ZIP to a temporary folder

Option B — clone with Git:

```bash
git clone https://github.com/4ag1oficial-oss/geoai-assistant.git
```

### Step 2: Install in QGIS

1. Open QGIS
2. Go to **Plugins → Manage and Install Plugins**
3. Click **Install from ZIP**
4. Select the file `dist/geoai_assistant-0.7.4.zip` (or the `geoai_assistant/` folder if not using the ZIP)
5. Enable the plugin **AXOLOTE_GeoAI Assistant**
6. Click its toolbar icon to open the dock

### Step 3: Install `openai` dependency

The plugin needs the Python package `openai>=1.0` in QGIS's Python environment.

- In most cases, the plugin will install it automatically on first use.
- Otherwise, go to **Settings → Connection → Install / repair openai dependency**.
- If it fails (offline), from a terminal with QGIS's Python:

```bash
# Example path (adjust to your QGIS installation)
"C:\Program Files\QGIS 3.40.5\apps\Python312\python.exe" -m pip install --user openai>=1.0
```

> ⚠️ Do not use `sys.executable -m pip` from the QGIS Python console; it may open another QGIS window.

### Step 4: Configure your AI provider

1. Open the **AXOLOTE_GeoAI Assistant** dock
2. Go to tab **⚙ Settings → Connection**
3. Configure:
   - **Endpoint**: example `https://integrate.api.nvidia.com/v1` (NVIDIA NIM) or `http://localhost:11434/v1` (local Ollama)
   - **Model**: example `nvidia/nemotron-3.5-lightning-30b-a3b` or `llama3.1`
   - **API Key**: your key (can be left empty if using local Ollama)
4. Click **Test connection**

### Step 5: Use the plugin

1. Write an instruction in Spanish or English (e.g. "calculate the area of each polygon in the active layer")
2. Review the generated PyQGIS code in the right panel
3. Click **Generate / Execute** only when you agree with the code

---

## 🔒 Seguridad / Security

- Tu clave de API se guarda en `QSettings` de QGIS, **nunca** en este repositorio ni en archivos del plugin.
- El código generado siempre se muestra y requiere tu confirmación explícita antes de ejecutarse.
- No se envían datos sensibles del proyecto a menos que tú los incluyas en la instrucción.

---

## 🤝 Contribuir

Consulta `CONTRIBUTING.md` para reportar errores o enviar mejoras.
