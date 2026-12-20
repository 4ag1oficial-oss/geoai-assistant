# AXOLOTE_GeoAI Assistant

[🇲🇽 Leer en español](README.es.md)

Open-source QGIS plugin that asks an OpenAI-compatible API for PyQGIS code. **You always see the code and explicitly confirm before anything runs.** Default provider: NVIDIA NIM; OpenAI, Groq, Ollama and other compatible endpoints can be configured.

## Features

- **Chat dock**: conversation and explanations on the left (you on the right, AXO on the left) and a **code-only panel** on the right (right-aligned in narrow docks).
- **Stop button**: while generating, *Send* becomes **■ Detener** (or press `Esc`). It cancels the in-flight request, restores the UI immediately, returns your text to the prompt and ignores late responses.
- **Clarifying questions**: when the instruction is too vague ("do it", "help me") or misses a key detail (which layer, buffer distance, reprojection CRS or filter field), AXO asks before calling the model. Answer with a quick option, type your answer, or pick **Generate anyway** / **Cancel**.
- **Dropdown menus** `⋯`: secondary actions of the code card (Edit, Copy, Dry-run, Undo), memory (Save to project, Clear), view (Context, Console) and console (Copy, Clear) are grouped in compact menus next to the primary button.
- **Clarification panel simplified**: AXO asks before calling the model when instructions are vague ("do it", "help me") or miss key details (layer, distance, CRS, field). Answer by typing or pick **Generate anyway** / **Cancel**.
- **Project-aware answers**: the prompt includes the real project title/file, active layer, layer IDs, fields, visibility, CRS, map extent and scale, so AXO names your layers and fields instead of inventing them.
- **Results console**: a always-visible panel shows `print()` output, errors, tracebacks and the layers created by each confirmed execution.
- **Conversation memory** (`geoai_memoria.json`): bounded JSON history (max 6 turns, ~6000 characters) stored temporarily in `~/.geoai/memoria/` and moved next to the saved `.qgz` project. Buttons **Guardar en proyecto** and **Borrar** (with confirmation); API keys are never stored.
- **Full Spanish/English** interface and explanations, switchable live from the dock or Settings.
- **AXO mascot**: pixel-art pink axolotl in 32×32 with periodic idle emotions (every 5 s) and reactions to requests, errors, copy/edit/undo and stop.
- **Live QGIS catalog + pre-flight validation**: generated code is checked against your real QGIS installation, with one automatic repair round on blocking errors.
- Background API calls with `QThread`/`QThreadPool`, AST validation, module allowlist, controlled import hook and safe execution namespace.
- Themes **axo**, **hacker**, **dark** and **light**, including readable dropdown popups and Python syntax highlighting.
- Technical, kawaii, simple, Mexican, pirate, formal and custom personalities. Personality changes explanations and messages only, never code.

## Requirements and installation

- QGIS 3.28 LTR or 3.34+ (tested with Qt5/Qt6 through `qgis.PyQt`).
- Python 3.9+ and `openai>=1.0` in the QGIS Python environment.
- Install `dist/geoai_assistant-0.7.4.zip` from **Plugins → Manage and Install Plugins → Install from ZIP**, or copy `geoai_assistant/` into your QGIS profile's `python/plugins/` directory.
- Enable **AXOLOTE_GeoAI Assistant** and click its toolbar action.

### If `openai` is missing or there is no internet

On first run without `openai`, the plugin offers a non-blocking automatic installation using QGIS' real Python interpreter. You can also use **Settings → Connection → Install / repair openai dependency**.

If automatic installation fails (offline computer or restricted network), the dialog shows a copyable manual command. From a terminal on a machine with internet you can download the wheel or install with `pip install --user openai` using the same Python that QGIS uses, then copy the installed package into QGIS' user `site-packages`. Never run `sys.executable -m pip` from the QGIS console: `sys.executable` may be `qgis-bin.exe` and will open another QGIS window.

If the provider retires a model (HTTP 410) or returns HTTP 404, open **Settings → Connection** and click **Detect available models** to query the endpoint with your key and pick a current model.

## Configuration and security

Open **⚙ Settings** and enter API key, endpoint and model in the **Connection** tab. Themes and language live in the **Appearance** tab. Defaults are NVIDIA NIM endpoint `https://integrate.api.nvidia.com/v1` and model `nvidia/nemotron-3.5-lightning-30b-a3b`. Keys are saved in QSettings, never in this repository or in the memory JSON. **Test connection** requests one token and does not write credentials to files.

### Using Ollama (local, no API key required)

Ollama runs models locally on your computer and exposes an OpenAI-compatible endpoint at `http://localhost:11434/v1`. No API key is needed — leave the **API Key** field empty (or type anything) and configure:

| Field | Value for Ollama |
|-------|------------------|
| Endpoint | `http://localhost:11434/v1` |
| Model | `llama3.1` (or any model you pulled with `ollama pull`) |
| API Key | *(leave empty)* |

First install Ollama from https://ollama.com, then pull a model:

```bash
ollama pull llama3.1
```

### Using free API providers

You can connect to any OpenAI-compatible endpoint. Recommended free-tier providers:

- **NVIDIA NIM** — https://build.nvidia.com/ (default endpoint)
- **Zhipu AI** — https://bigmodel.cn/ (Chinese provider, free tier available)
- **Google Gemini Studio** — https://aistudio.google.com/ (free tier available)

For each provider, create an account, get an API key, and enter it in the plugin's **Settings → Connection** tab together with the provider's endpoint and model name.

> ⚠️ **Never commit your API key to this repository.** Keys are stored only in your local QSettings, never in code or in the repository.

Generated code is not executed automatically. Review it in the code panel, edit if needed, click **Run in QGIS**, then confirm the warning. The executor injects `QgsProject` and `processing` (when QGIS provides it) and allows imports only from the allowlist. Validation is a safety layer, not a sandbox: only run code you understand. Execution errors are logged to `~/.qgis/geoai_assistant.log`; API keys are not logged.

### QGIS command fidelity

The plugin reads your live QGIS installation (version, processing providers and the full algorithm registry) and only offers algorithm ids that really exist, filtered by your instruction. Generated code is pre-flight checked against the real QGIS — unknown classes, algorithm ids, parameter names and missing required parameters — and when something does not exist the model gets one automatic repair round using the exact errors. The code card shows **Verificado contra tu QGIS** (or the warning count), and **Simular** lists every problem found with line numbers and close-match suggestions. **Deshacer** removes the layers created by the last run, even after a failed run.

Generated code crashes never leave you guessing: the error dialog shows the real QGIS error, plain-language advice and a **Reintentar con este error** button that sends the error to AXO for a fix. **Deshacer** removes layers created before the crash.

Before running, AXO deterministically normalizes common model mistakes such as `QgsFields.name()` (`fields.name(i)` → `fields.at(i).name()` and `fields.name()` → `fields.names()`) and legacy algorithm prefixes (`qgs:` → `native:`). The prompt requires real QGIS 3 methods, valid `processing.run` parameters and a final `print(...)` summary.

## Who is it for?

This plugin is for **GIS specialists who know their layers and analyses but do not write PyQGIS**. You describe the result you want ("buffer of 500 m", "dissolve the active layer"), review the generated code and confirm before it runs. It is **not** a replacement for the QGIS Python console or for developers who need full programmatic control.

## Memory

The plugin remembers your last turns so follow-up instructions such as "ahora disuélvelo" work. Memory is stored as JSON:

- While the project has no saved path: temporary file `~/.geoai/memoria/sesion-<pid>.json`.
- Once the project is saved (`.qgz`): automatically next to it as `geoai_memoria.json`.
- Limits: 6 turns, ~6000 characters sent to the model; long code/explanations/errors are trimmed.
- Use **Borrar** to clear it (asks for confirmation) or **Guardar en proyecto** to force saving next to the project.
- Only instructions, code, explanations and error summaries are stored — never your API key. Credential-looking strings (`sk-…`, `nvapi-…`, `Bearer …`) are redacted before writing.
- When code fails while running, the real QGIS error is attached to the turn and offered to AXO with **Reintentar con este error**.

## Validation

Before announcing a stable release, follow the checklist in [VALIDACION_EN_VIVO.md](VALIDACION_EN_VIVO.md) inside QGIS 3.28 LTR and 3.40.

## AXO

AXO is the pixel-art pink axolotl in `resources/axo_sprite.png` (96×96, generated with `axolote_pixel.py`); the plugin icon is generated from the same art. Personal icons placed in `~/.geoai/axo/` (`%USERPROFILE%\.geoai\axo` on Windows) still take priority over the built-in sprite and remain on your computer, ignored by Git (`**/axo/`).

States: `idle`, `thinking`, `success`, `error`, `welcome` (base) plus `happy`, `sad`, `sleepy`, `surprised` and `angry`. While resting, AXO cycles every 5 seconds through `idle → happy → sleepy → surprised → welcome`. It reacts to events: requesting code → `thinking`; successful run/copy/undo → `happy`; editing/successful dry-run → `surprised`; dry-run problems or failed run → `sad`; connection/API failure → `angry`; stop → `idle`.

Required base icon names (PNG or SVG, any size; rendered preserving aspect ratio): `idle.png`, `thinking.png`, `success.png`, `error.png`, `welcome.png`. Optional `kawaii.png`, `tech.png` and `mexican.png` override the base state for those personalities. Missing files use `resources/axo_fallback/`.

## Themes

Choose **axo**, **hacker**, **dark** or **light** in **Settings → Appearance**. Combo-box dropdowns are explicitly styled per theme so they stay readable. Theme changes apply immediately to the dock and to new dialogs.

## Personalities

Personality affects the welcome copy, rotating waiting messages, success/error messages and the explanation after `---`. The invariant system prompt explicitly prohibits comments, jokes and personality-specific variable names in code.

Select **Custom ✏️** in Settings to write an explanation tone plus one success/error message per line. It is stored as JSON in QSettings under `personality/custom_profile`. Empty fields use safe defaults.

## Development

```bash
python -m venv .venv
# activate .venv using your platform
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
pytest
```

Unit tests use lightweight QGIS stubs and pytest-qt; plugin loading and real PyQGIS execution must also be tested inside QGIS. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Repository layout

The QGIS package is `geoai_assistant/`; its `metadata.txt` must stay at that package root in the installable ZIP. CI runs lint, formatting and tests on Ubuntu/Python 3.11 and builds the ZIP. Tags `vX.Y.Z` create GitHub releases.

## License

GPL-2.0-or-later. No AI models or personal icons are distributed.
