"""Conversation memory stored as a small versioned JSON file.

The memory lives in a temporary file while the QGIS project has no path and is
saved next to the ``.qgz`` project (``geoai_memoria.json``) as soon as the
project has one. It never stores credentials, only the exchanges needed for
follow-up instructions.
"""

import json
import os
import re
from datetime import datetime
from pathlib import Path

MEMORY_FILENAME = "geoai_memoria.json"
MEMORY_VERSION = 1
MAX_TURNS = 6
MAX_CODE = 4000
MAX_EXPLANATION = 500
MAX_ERROR = 300
MAX_TOTAL = 6000
SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\bnvapi-[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{8,}"),
)


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _redact_secrets(text):
    """Mask credential-looking strings so memory never stores an API key."""
    text = str(text or "")
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[credencial oculta]", text)
    return text


def project_memory_path(project=None):
    """Return the memory file path next to the saved QGIS project, or None."""
    try:
        if project is None:
            from qgis.core import QgsProject

            project = QgsProject.instance()
        filename = str(project.fileName() or "").strip()
    except Exception:
        return None
    if not filename:
        return None
    try:
        return Path(filename).resolve().parent / MEMORY_FILENAME
    except OSError:
        return Path(filename).parent / MEMORY_FILENAME


def temp_memory_path():
    """Return the temporary session memory path under ``~/.geoai``."""
    return Path.home() / ".geoai" / "memoria" / f"sesion-{os.getpid()}.json"


def _trim(text, limit):
    text = str(text or "")
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


class ConversationMemory:
    """Bounded conversation history with JSON persistence."""

    def __init__(self, project_path=None, temp_path=None):
        self.project_path = Path(project_path) if project_path else None
        self.temp_path = Path(temp_path) if temp_path else temp_memory_path()
        self.created = _now()
        self.updated = self.created
        self.turns = []
        self.load()

    # ------------------------------------------------------------- storage
    @property
    def path(self):
        return self.project_path or self.temp_path

    @property
    def saved_in_project(self):
        return self.project_path is not None

    def load(self):
        """Load the JSON file tolerantly; corrupt or older data starts clean."""
        path = self.path
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError):
            return False
        if not isinstance(data, dict) or data.get("version") != MEMORY_VERSION:
            return False
        raw_turns = data.get("turnos")
        if not isinstance(raw_turns, list):
            return False
        turns = []
        for item in raw_turns:
            if not isinstance(item, dict):
                continue
            instruction = str(item.get("instruccion") or "").strip()
            if not instruction:
                continue
            turns.append(
                {
                    "instruccion": _trim(_redact_secrets(instruction), 1000),
                    "codigo": _trim(_redact_secrets(item.get("codigo")), MAX_CODE),
                    "explicacion": _trim(_redact_secrets(item.get("explicacion")), MAX_EXPLANATION),
                    "error": _trim(_redact_secrets(item.get("error")), MAX_ERROR),
                    "capas_creadas": [str(name) for name in item.get("capas_creadas") or []][:20],
                    "ok": bool(item.get("ok", True)),
                    "fecha": str(item.get("fecha") or self.created),
                }
            )
        self.turns = turns[-MAX_TURNS:]
        self.created = str(data.get("creado") or self.created)
        self.updated = str(data.get("actualizado") or self.updated)
        return True

    def to_dict(self):
        return {
            "version": MEMORY_VERSION,
            "proyecto": str(self.project_path) if self.project_path else None,
            "creado": self.created,
            "actualizado": self.updated,
            "turnos": list(self.turns),
        }

    def save(self, path=None):
        target = Path(path) if path else self.path
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
            return True
        except OSError:
            return False

    def refresh_storage(self, project_path=None):
        """Move the memory next to the project once it has a saved path."""
        if not project_path:
            return False
        project_path = Path(project_path)
        if self.project_path == project_path:
            self.save()
            return False
        old_temp = None if self.project_path is not None else self.temp_path
        self.project_path = project_path
        self.save()
        if old_temp is not None:
            try:
                old_temp.unlink()
            except OSError:
                pass
        return True

    # -------------------------------------------------------------- turns
    def add_turn(self, instruction, code="", explanation="", created_layers=None, ok=True, error=""):
        instruction = str(instruction or "").strip()
        if not instruction:
            return
        self.turns.append(
            {
                "instruccion": _trim(_redact_secrets(instruction), 1000),
                "codigo": _trim(_redact_secrets(code), MAX_CODE),
                "explicacion": _trim(_redact_secrets(explanation), MAX_EXPLANATION),
                "error": _trim(_redact_secrets(error), MAX_ERROR),
                "capas_creadas": [str(name) for name in created_layers or []][:20],
                "ok": bool(ok),
                "fecha": _now(),
            }
        )
        self.turns = self.turns[-MAX_TURNS:]
        self.updated = _now()
        self.save()

    def attach_layers(self, names):
        """Record the layers a run created on the most recent turn."""
        names = [str(name) for name in names or [] if str(name).strip()]
        if not names or not self.turns:
            return
        self.turns[-1]["capas_creadas"] = names[:20]
        self.updated = _now()
        self.save()

    def record_execution(self, ok, error="", created_layers=None):
        """Store the real execution outcome on the most recent turn."""
        if not self.turns:
            return
        turn = self.turns[-1]
        turn["ok"] = bool(ok)
        if created_layers is not None:
            turn["capas_creadas"] = [str(name) for name in created_layers][:20]
        if ok:
            turn["error"] = ""
        else:
            turn["error"] = _trim(_redact_secrets(error) or "Error de ejecución", MAX_ERROR)
        self.updated = _now()
        self.save()

    def clear(self):
        self.turns = []
        self.updated = _now()
        self.save()

    def history_for_model(self):
        """Recent turns bounded in count and characters (newest kept first)."""
        selected = []
        total = 0
        for turn in reversed(self.turns):
            size = (
                len(turn.get("instruccion", ""))
                + len(turn.get("codigo", ""))
                + len(turn.get("explicacion", ""))
                + len(turn.get("error", ""))
            )
            if selected and total + size > MAX_TOTAL:
                break
            selected.append(turn)
            total += size
        selected.reverse()
        return selected
