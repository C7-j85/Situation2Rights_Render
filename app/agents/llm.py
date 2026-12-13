"""LLM access for the agents: a tiny protocol, JSON parsing/validation with one repair retry."""
from __future__ import annotations

import json
import re
from typing import Protocol

from app.schemas._compat import ValidationError


class LLMError(Exception):
    pass


class LLM(Protocol):
    def is_configured(self) -> bool: ...
    def generate_json(self, prompt: str, schema=None, system: str | None = None) -> str: ...


SYSTEM = ("You assist an educational legal-awareness tool for Indian citizens. Rules: use ONLY the facts and the numbered "
          "evidence provided; never write or paraphrase statutory wording from memory (quote only verbatim substrings of "
          "the evidence); never say a violation definitely occurred; never predict a court's decision or guarantee a "
          "remedy; separate what the user stated from your assumptions; if facts are missing say so. Return JSON only.")


def _loads(text: str):
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return json.loads(t)


def llm_json(llm: LLM, prompt: str, schema, retries: int = 1):
    """Call the LLM, parse + validate against `schema`; on failure retry once quoting the error."""
    last = ""
    for attempt in range(retries + 1):
        p = prompt if attempt == 0 else f"{prompt}\n\nYour previous reply was invalid ({last}). Return valid JSON matching the schema."
        raw = llm.generate_json(p, schema, SYSTEM)
        try:
            return schema.model_validate(_loads(raw))
        except (json.JSONDecodeError, ValidationError, ValueError, TypeError) as exc:
            last = str(exc)[:200]
    raise LLMError(f"LLM output failed validation: {last}")
