"""Local chat history saved on the user's computer.

Every conversation is stored as a small JSON file under
``~/.geoai/historial/chats.json``. It never stores credentials (the same
secret redaction as the conversation memory is applied) and keeps a bounded
number of chats so the file cannot grow forever.
"""

import json
import uuid
from datetime import datetime
from pathlib import Path

from .memory import _redact_secrets, _trim

HISTORY_VERSION = 1
MAX_CHATS = 50
MAX_MESSAGES = 200
MAX_MESSAGE_TEXT = 4000
MAX_TITLE = 70
MAX_TURNS = 6


def _now():
    return datetime.now().isoformat(timespec="seconds")


def history_path():
    """Return the history file path under the user's home folder."""
    return Path.home() / ".geoai" / "historial" / "chats.json"


def _clean_messages(raw_messages):
    messages = []
    for item in raw_messages or []:
        if not isinstance(item, dict):
            continue
        text = _trim(_redact_secrets(item.get("text")), MAX_MESSAGE_TEXT)
        if not text.strip():
            continue
        role = "user" if item.get("role") == "user" else "assistant"
        messages.append(
            {
                "role": role,
                "author": _trim(_redact_secrets(item.get("author")), 60),
                "text": text,
                "fecha": str(item.get("fecha") or _now()),
            }
        )
    return messages[-MAX_MESSAGES:]


def _clean_turns(raw_turns):
    turns = []
    for item in raw_turns or []:
        if isinstance(item, dict):
            turns.append(item)
    return turns[-MAX_TURNS:]


class ChatHistoryStore:
    """Bounded list of conversations with JSON persistence."""

    def __init__(self, path=None):
        self.path = Path(path) if path else history_path()
        self.chats = []
        self.load()

    # ------------------------------------------------------------- storage
    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError):
            return False
        if not isinstance(data, dict) or data.get("version") != HISTORY_VERSION:
            return False
        raw_chats = data.get("chats")
        if not isinstance(raw_chats, list):
            return False
        chats = []
        for item in raw_chats:
            if not isinstance(item, dict):
                continue
            chat_id = str(item.get("id") or "").strip()
            if not chat_id:
                continue
            chats.append(
                {
                    "id": chat_id,
                    "titulo": _trim(_redact_secrets(item.get("titulo")), MAX_TITLE),
                    "creado": str(item.get("creado") or _now()),
                    "actualizado": str(item.get("actualizado") or _now()),
                    "mensajes": _clean_messages(item.get("mensajes")),
                    "turnos": _clean_turns(item.get("turnos")),
                }
            )
        self.chats = chats[:MAX_CHATS]
        return True

    def save(self):
        payload = {"version": HISTORY_VERSION, "chats": self.chats[:MAX_CHATS]}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            return True
        except OSError:
            return False

    # --------------------------------------------------------------- chats
    def new_chat(self, title=""):
        now = _now()
        chat = {
            "id": uuid.uuid4().hex,
            "titulo": _trim(_redact_secrets(title), MAX_TITLE),
            "creado": now,
            "actualizado": now,
            "mensajes": [],
            "turnos": [],
        }
        self.chats.insert(0, chat)
        self.chats = self.chats[:MAX_CHATS]
        self.save()
        return chat

    def get(self, chat_id):
        for chat in self.chats:
            if chat["id"] == chat_id:
                return chat
        return None

    def add_message(self, chat_id, role, author, text):
        chat = self.get(chat_id)
        if chat is None:
            return None
        text = _trim(_redact_secrets(text), MAX_MESSAGE_TEXT)
        if not text.strip():
            return None
        role = "user" if role == "user" else "assistant"
        chat["mensajes"].append(
            {
                "role": role,
                "author": _trim(_redact_secrets(author), 60),
                "text": text,
                "fecha": _now(),
            }
        )
        chat["mensajes"] = chat["mensajes"][-MAX_MESSAGES:]
        if role == "user" and not chat.get("titulo"):
            title = " ".join(text.split())
            chat["titulo"] = _trim(title, MAX_TITLE)
        chat["actualizado"] = _now()
        self.save()
        return chat

    def set_turns(self, chat_id, turns):
        chat = self.get(chat_id)
        if chat is None:
            return False
        chat["turnos"] = _clean_turns(turns)
        chat["actualizado"] = _now()
        self.save()
        return True

    def rename(self, chat_id, title):
        chat = self.get(chat_id)
        if chat is None:
            return False
        title = _trim(_redact_secrets(title), MAX_TITLE)
        if title:
            chat["titulo"] = title
            chat["actualizado"] = _now()
            self.save()
            return True
        return False

    def delete(self, chat_id):
        before = len(self.chats)
        self.chats = [chat for chat in self.chats if chat["id"] != chat_id]
        if len(self.chats) != before:
            self.save()
            return True
        return False

    def sorted_chats(self):
        """Chats ordered by most recently updated first."""
        return sorted(self.chats, key=lambda chat: str(chat.get("actualizado") or ""), reverse=True)
