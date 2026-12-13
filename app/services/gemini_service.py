"""All Gemini communication lives here. The API key is read from GEMINI_API_KEY and never logged.

Model ids were checked against https://ai.google.dev/gemini-api/docs/models (Dec 2026): gemini-3.5-flash,
gemini-3.5-flash-lite and gemini-3.1-flash-lite are listed as stable. If the configured model is rejected as
unknown/retired, the service automatically tries the fallbacks below and remembers the one that worked.
"""
from __future__ import annotations

import os
import time

from app.config import get_settings

PLACEHOLDER = "YOUR_GOOGLE_AI_STUDIO_API_KEY"
FALLBACK_MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash"]


class GeminiUnavailable(Exception):
    """Raised with a user-safe message (never contains the key)."""


class GeminiService:
    _working_model: str | None = None   # shared across instances once a model has succeeded
    _client_obj = None
    _client_key = None
    _no_thinking_cfg = False             # set if the API/SDK rejects the thinking setting
    TIMEOUT_MS = 60_000                  # per request; a hung call must not freeze the whole analysis

    def __init__(self, model: str | None = None):
        self.model = model or get_settings().gemini_model

    @staticmethod
    def _key() -> str:
        return os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'")

    def is_configured(self) -> bool:
        k = self._key()
        return bool(k) and k != PLACEHOLDER

    def _client(self):
        if not self.is_configured():
            raise GeminiUnavailable("GEMINI_API_KEY is not set. Create a key at https://aistudio.google.com/ and put it in .env.")
        try:
            from google import genai
        except Exception as exc:
            raise GeminiUnavailable(f"google-genai SDK is not installed ({type(exc).__name__}).") from None
        if GeminiService._client_obj is None or GeminiService._client_key != self._key():   # reuse the HTTP client (saves a TLS handshake per call)
            try:
                from google.genai import types
                GeminiService._client_obj = genai.Client(api_key=self._key(), http_options=types.HttpOptions(timeout=self.TIMEOUT_MS))
            except Exception:
                GeminiService._client_obj = genai.Client(api_key=self._key())
            GeminiService._client_key = self._key()
        return GeminiService._client_obj

    @staticmethod
    def _thinking(types, model: str):
        """Structured extraction does not need long 'thinking'; limiting it is the biggest latency saver on Gemini 2.5/3.x."""
        if GeminiService._no_thinking_cfg:
            return None
        try:
            if model.startswith("gemini-2.5"):
                return types.ThinkingConfig(thinking_budget=0 if "flash" in model else 512)
            return types.ThinkingConfig(thinking_level="low")
        except Exception:
            return None

    def _safe(self, exc: Exception) -> str:
        msg = str(exc)
        return msg.replace(self._key(), "***") if self._key() else msg

    def _candidates(self) -> list[str]:
        first = GeminiService._working_model or self.model
        return [first] + [m for m in [self.model, *FALLBACK_MODELS] if m != first]

    @staticmethod
    def _model_problem(msg: str) -> bool:
        m = msg.lower()
        return ("404" in m or "not found" in m or "not_found" in m or "is not supported" in m or "no longer available" in m)

    def generate_json(self, prompt: str, schema=None, system: str | None = None) -> str:
        client = self._client()
        from google.genai import types
        last = ""
        for model in self._candidates():
            for attempt in range(2):          # one short retry for transient 429/503
                try:
                    kw = dict(response_mime_type="application/json", response_schema=schema, system_instruction=system, temperature=0.1)
                    th = self._thinking(types, model)
                    if th is not None:
                        kw["thinking_config"] = th
                    cfg = types.GenerateContentConfig(**kw)
                    text = client.models.generate_content(model=model, contents=prompt, config=cfg).text
                    if text:
                        GeminiService._working_model = model
                        return text
                    last = "empty response"
                    break
                except Exception as exc:
                    last = f"{type(exc).__name__}: {self._safe(exc)[:300]}"
                    low = last.lower()
                    if "thinking" in low and not GeminiService._no_thinking_cfg:     # this model does not accept the setting: retry without it
                        GeminiService._no_thinking_cfg = True
                        continue
                    if any(c in low for c in ("api key not valid", "api_key_invalid", "permission_denied", "401", "403")):
                        raise GeminiUnavailable(f"Gemini rejected the API key or the request ({last}). Check GEMINI_API_KEY in .env.") from None
                    if any(c in low for c in ("429", "503", "unavailable", "resource_exhausted", "overloaded")) and attempt == 0:
                        time.sleep(2.5)
                        continue
                    if self._model_problem(low):
                        break                 # try the next candidate model
                    break
        raise GeminiUnavailable(f"Gemini request failed ({last}).")

    def list_models(self) -> list[str]:
        client = self._client()
        try:
            return [m.name for m in client.models.list()]
        except Exception as exc:
            raise GeminiUnavailable(f"Could not list models: {self._safe(exc)[:300]}") from None

    def probe(self) -> dict:
        """Tiny live call used by /api/llm-check so the user can see whether Gemini really works."""
        if not self.is_configured():
            return {"ok": False, "error": "GEMINI_API_KEY is not set"}
        try:
            self.generate_json('Return exactly {"ok": true}')
            return {"ok": True, "model": GeminiService._working_model or self.model}
        except GeminiUnavailable as exc:
            return {"ok": False, "error": str(exc)}
