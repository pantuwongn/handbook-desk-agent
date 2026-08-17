"""A small in-process answer cache.

The handbook changes a few times a year and the same dozen questions arrive every week, so an
identical question is answered from memory rather than re-running retrieval and the model.
"""

from __future__ import annotations

import hashlib
from typing import Any

from handbook_desk import obs

_STORE: dict[str, dict[str, Any]] = {}


def _key(question: str, locale: str, plan_tier: str) -> str:
    # Locale belongs in the key: the Thai and English handbooks answer the same question
    # with different numbers, so a key without it serves one to the other.
    raw = f"{question.strip().lower()}|{locale}|{plan_tier}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def get(question: str, locale: str, plan_tier: str) -> dict[str, Any] | None:
    key = _key(question, locale, plan_tier)
    hit = _STORE.get(key)
    with obs.span("cache_lookup", "TOOL", **{"input.value": {"key": key}}) as sp:
        obs.set_output(sp, {"hit": hit is not None})
        return hit


def put(question: str, locale: str, plan_tier: str, answer: dict[str, Any]) -> None:
    _STORE[_key(question, locale, plan_tier)] = answer


def clear() -> None:
    _STORE.clear()
