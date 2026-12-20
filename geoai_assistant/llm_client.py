"""OpenAI-compatible HTTP client with no bundled AI models.

The client is defensive on purpose: users often paste an endpoint with a
trailing ``/chat/completions``, no scheme, or a stray slash, and model ids come
and go. Normalizing the endpoint and translating transport errors into
actionable messages makes the connection far less fragile.
"""

import re
import threading
from urllib.parse import urlparse

from .i18n import tr
from .prompts import (
    build_system_prompt,
    looks_like_code,
    parse_clarifications,
    split_response,
    validate_generated_code,
)
from .qgis_catalog import algorithm_ids, qgis_version
from .qgis_compat import normalize_generated_code
from .qgis_preflight import has_blocking_issues, preflight

DEFAULT_TIMEOUT = 90.0
DEFAULT_RETRIES = 2
MAX_REPAIRS = 2
MAX_REPAIR_ALGORITHMS = 140

# Providers that work without a real API key (e.g. local Ollama).
_NO_KEY_PROVIDERS = ("ollama", "localhost", "127.0.0.1", "0.0.0.0")


class GenerationCancelled(Exception):
    """Raised when the user stops an in-flight generation."""


def _history_messages(history):
    """Turn stored conversation memory into chat messages."""
    messages = []
    for turn in history or []:
        if not isinstance(turn, dict):
            continue
        instruction = str(turn.get("instruccion") or "").strip()
        if not instruction:
            continue
        code = str(turn.get("codigo") or "").strip()
        explanation = str(turn.get("explicacion") or "").strip()
        error = str(turn.get("error") or "").strip()
        messages.append({"role": "user", "content": instruction})
        if code:
            content = code + ("\n---\n" + explanation if explanation else "")
            if error:
                content += "\nERROR AL EJECUTAR EN QGIS: " + error
        else:
            content = "ERROR: " + (error or explanation or "sin código")
        messages.append({"role": "assistant", "content": content})
    return messages


def _repair_message(report, language):
    lines = [tr("llm.repair.header", language)]
    for issue in report:
        if issue["level"] != "error":
            continue
        line = tr("llm.repair.issue", language, line=issue["line"], message=issue["message"])
        if issue.get("suggestion"):
            line += tr("llm.repair.suggestion", language, suggestion=issue["suggestion"])
        lines.append(line)
    # Tell the model exactly which QGIS and which algorithm ids exist in this
    # installation so the fix does not reintroduce version-specific commands.
    ids = algorithm_ids()
    if ids:
        listed = ", ".join(sorted(ids)[:MAX_REPAIR_ALGORITHMS])
    else:
        listed = "usa solo los IDs verificados del contexto del proyecto"
    lines.append(
        tr(
            "llm.repair.environment",
            language,
            version=qgis_version() or "desconocida",
            algorithms=listed,
        )
    )
    return "\n".join(lines)


class LLMError(RuntimeError):
    pass


def normalize_endpoint(endpoint):
    """Return a clean ``.../v1`` base URL for the OpenAI client.

    Accepts values such as ``integrate.api.nvidia.com/v1``,
    ``https://host/v1/`` or ``https://host/v1/chat/completions`` and turns them
    into ``https://host/v1``. Raises ``ValueError`` when nothing usable remains.
    """
    raw = (endpoint or "").strip()
    if not raw:
        raise ValueError("empty endpoint")
    raw = raw.rstrip("/")
    raw = re.sub(r"/chat/completions$", "", raw, flags=re.IGNORECASE)
    raw = raw.rstrip("/")
    if not re.match(r"^https?://", raw, re.IGNORECASE):
        raw = "https://" + raw
    parsed = urlparse(raw)
    if not parsed.netloc:
        raise ValueError("invalid endpoint")
    if not re.search(r"/v\d+(?:\.\d+)?$", parsed.path.rstrip("/")):
        raw = raw.rstrip("/") + "/v1"
    return raw


class LLMClient:
    def __init__(
        self,
        api_key,
        endpoint,
        model,
        client=None,
        language=None,
        timeout=DEFAULT_TIMEOUT,
        max_retries=DEFAULT_RETRIES,
    ):
        self.api_key = api_key
        self.endpoint = endpoint
        self.model = model
        self._client = client
        self.language = language
        self.timeout = timeout
        self.max_retries = max_retries
        self._cancel = threading.Event()
        try:
            self.endpoint = normalize_endpoint(endpoint)
        except ValueError:
            # Keep the raw value so the UI can show it; validation happens on use.
            self.endpoint = (endpoint or "").strip()

    # ---------------------------------------------------------------- errors
    def _friendly_error(self, exc, prefix_key, language=None):
        language = language or self.language
        prefix = tr(prefix_key, language)
        status = getattr(exc, "status_code", None)
        name = type(exc).__name__.lower()

        if status == 410:
            return tr("error.410", language, prefix=prefix, model=self.model)
        if status == 404:
            return tr("error.404", language, prefix=prefix, model=self.model)
        if status in (401, 403):
            return tr("error.401", language, prefix=prefix, status=status)
        if status == 429:
            return tr("error.429", language, prefix=prefix)
        if status == 400:
            return tr("error.invalid_request", language, prefix=prefix, status=status, model=self.model)
        if status is None and "timeout" in name:
            return tr("error.timeout", language, prefix=prefix)
        if status is None and "connection" in name:
            return tr("error.connection", language, prefix=prefix)
        return tr("error.generic", language, prefix=prefix, message=exc)

    @property
    def client(self):
        if self._client is None:
            # Ollama and other local endpoints do not require a real API key.
            # Any non-empty dummy value satisfies the OpenAI client.
            api_key = self.api_key or "ollama"
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise LLMError(tr("error.missing_openai", self.language)) from exc
            try:
                endpoint = normalize_endpoint(self.endpoint)
            except ValueError as exc:
                raise LLMError(tr("error.endpoint", self.language, endpoint=self.endpoint)) from exc
            self.endpoint = endpoint
            self._client = OpenAI(
                api_key=api_key,
                base_url=endpoint,
                timeout=self.timeout,
                max_retries=self.max_retries,
            )
        return self._client

    # ------------------------------------------------------------ cancel
    @property
    def cancelled(self):
        return self._cancel.is_set()

    def cancel(self):
        """Abort the in-flight request (closing the HTTP client wakes it up)."""
        self._cancel.set()
        client = self._client
        close = getattr(client, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass

    def _check_cancelled(self):
        if self._cancel.is_set():
            raise GenerationCancelled("Petición detenida.")

    # -------------------------------------------------------------- requests
    def _create_completion(self, **kwargs):
        """Call the API, retrying once without temperature if it is rejected."""
        self._check_cancelled()
        try:
            result = self.client.chat.completions.create(**kwargs)
        except GenerationCancelled:
            raise
        except Exception as exc:
            if self._cancel.is_set():
                raise GenerationCancelled("Petición detenida.") from exc
            status = getattr(exc, "status_code", None)
            text = str(exc).lower()
            if status == 400 and "temperature" in text and "temperature" in kwargs:
                kwargs.pop("temperature", None)
                return self.client.chat.completions.create(**kwargs)
            raise
        self._check_cancelled()
        return result

    # ------------------------------------------------------------- generation
    def generate(self, instruction, context="", personality=None, language=None, history=None):
        language = language or self.language
        if not instruction.strip():
            raise LLMError(tr("error.empty_instruction", language))
        self._check_cancelled()
        system_prompt = build_system_prompt(context, personality, language)
        history_messages = _history_messages(history)
        try:
            response = self._create_completion(
                model=self.model,
                messages=[{"role": "system", "content": system_prompt}]
                + history_messages
                + [{"role": "user", "content": instruction}],
                temperature=0.1,
            )
            text = response.choices[0].message.content or ""
        except GenerationCancelled:
            raise
        except LLMError:
            raise
        except Exception as exc:
            if self._cancel.is_set():
                raise GenerationCancelled("Petición detenida.") from exc
            raise LLMError(self._friendly_error(exc, "error.contact_model", language)) from exc
        self._check_cancelled()
        questions = parse_clarifications(text)
        if questions:
            # The model chose to ask structured multiple-choice questions
            # instead of guessing. The UI shows ALL options and lets the user
            # type their own answer, then resends the answers to the model.
            return {
                "code": "",
                "explanation": "",
                "questions": questions,
                "clarification": True,
                "system_prompt": system_prompt,
                "report": [],
                "repairs": 0,
            }
        code, explanation = split_response(text)
        if not code or not looks_like_code(code):
            # Conversational answer (greeting, thanks, capability question…):
            # never force code or run the preflight validator on plain text.
            reply = str(text or "").strip()
            if not reply:
                raise LLMError(tr("error.empty_response", language))
            return {
                "code": "",
                "explanation": reply,
                "questions": [],
                "system_prompt": system_prompt,
                "report": [],
                "repairs": 0,
                "conversational": True,
            }
        try:
            validate_generated_code(code)
        except ValueError as exc:
            raise LLMError(str(exc)) from exc
        code = normalize_generated_code(code)
        report = preflight(code)
        repairs = 0
        while has_blocking_issues(report) and repairs < MAX_REPAIRS:
            repairs += 1
            try:
                response = self._create_completion(
                    model=self.model,
                    messages=[{"role": "system", "content": system_prompt}]
                    + history_messages
                    + [
                        {"role": "user", "content": instruction},
                        {"role": "assistant", "content": code},
                        {"role": "user", "content": _repair_message(report, language)},
                    ],
                    temperature=0.1,
                )
            except GenerationCancelled:
                raise
            except LLMError:
                raise
            except Exception as exc:
                if self._cancel.is_set():
                    raise GenerationCancelled("Petición detenida.") from exc
                raise LLMError(self._friendly_error(exc, "error.contact_model", language)) from exc
            self._check_cancelled()
            repaired_code, repaired_explanation = split_response(response.choices[0].message.content or "")
            if not repaired_code:
                break
            try:
                validate_generated_code(repaired_code)
            except ValueError:
                break
            code, explanation = normalize_generated_code(repaired_code), repaired_explanation
            report = preflight(code)
        return {
            "code": code,
            "explanation": explanation,
            "questions": [],
            "system_prompt": system_prompt,
            "report": report,
            "repairs": repairs,
        }

    def test_connection(self):
        try:
            response = self._create_completion(
                model=self.model,
                messages=[{"role": "user", "content": "Responde únicamente: OK / Reply only: OK"}],
                max_tokens=1,
            )
            return bool(response.choices)
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(self._friendly_error(exc, "error.test_failed")) from exc

    def list_models(self):
        try:
            models = self.client.models.list()
            return sorted(model.id for model in models if getattr(model, "id", None))
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(self._friendly_error(exc, "error.list_models")) from exc
