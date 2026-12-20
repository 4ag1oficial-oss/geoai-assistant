# Contributing / Contribuir

Thanks for improving AXOLOTE_GeoAI Assistant. / Gracias por mejorar el plugin.

## Workflow / Flujo

1. Open an issue describing a bug or feature. / Abre un issue describiendo el error o función.
2. Fork, create a focused branch and keep changes minimal. / Haz fork, crea una rama enfocada y cambios mínimos.
3. Create a virtual environment and install `requirements-dev.txt`.
4. Run `ruff check .`, `ruff format --check .` and `pytest` before submitting.
5. Update English and Spanish docs when behavior changes. / Actualiza ambas documentaciones.
6. Add tests for fixes and features; test real QGIS integration manually when relevant.
7. Submit a pull request with behavior, tests and screenshots for UI changes.

## Rules / Reglas

- Python 3.9+, QGIS 3.28/3.34+, imports through `qgis.PyQt` (never import `PyQt5`/`PyQt6` directly in plugin code; `test_compat.py` enforces it).
- Only runtime dependency: `openai>=1.0`.
- Never block the UI during network calls.
- Never auto-execute generated code. Preserve explicit review and confirmation.
- Personality must never affect generated code, comments or variable names.
- Never commit API keys, `.env`, personal AXO icons or local paths.
- Never write credentials to memory; `memory.py` redacts `sk-…`, `nvapi-…` and `Bearer …`.
- Follow semantic versioning and Keep a Changelog; versions must match across `metadata.txt`, `pyproject.toml`, `CHANGELOG.md` and both READMEs.

## Compatibility checklist / Lista de compatibilidad

Before calling a version stable, run the guide in [VALIDACION_EN_VIVO.md](VALIDACION_EN_VIVO.md) on:

- QGIS **3.28 LTR** (Qt5).
- QGIS **3.40.x** (Qt5 and, when available, Qt6 build).

CI runs ruff and pytest on Python 3.9 and 3.11. Unit tests use QGIS stubs, so live QGIS checks are still required for PyQGIS execution and UI behavior.

By contributing you agree to license your work under GPL-2.0-or-later and follow the Code of Conduct.
