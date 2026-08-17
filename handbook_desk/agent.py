"""The policy desk: one question in, one cited answer out.

    cache → retrieve → rank → (tools) → model → answer

The whole run sits under one root span carrying the question, so a wrong answer can be
re-run from the trace alone.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from handbook_desk import cache, llm, obs, rank, retrieve, tools

_MONEY = re.compile(r"([\d,]+(?:\.\d{1,2})?)\s*(THB|USD|EUR|GBP|SGD|JPY|AUD|CNY)\b", re.IGNORECASE)
_BENEFITS = ("dental", "optical", "physio")

NO_POLICY = "I do not have that policy in the handbook."


def _wants_coverage(question: str) -> str | None:
    lowered = question.lower()
    return next((b for b in _BENEFITS if b in lowered), None)


def _wants_conversion(question: str) -> tuple[str, str] | None:
    match = _MONEY.search(question)
    if not match:
        return None
    return match.group(1), match.group(2).upper()


def ask(
    question: str,
    *,
    locale: str = "en",
    plan_tier: str = "basic",
    member_id: str = "unknown",
    today: date | None = None,
) -> dict[str, Any]:
    """Answer `question` from the handbook, with the section it came from."""
    with obs.span(
        "handbook_desk.ask",
        "CHAIN",
        **{"input.value": {"question": question, "locale": locale, "plan_tier": plan_tier}},
    ) as root:
        root.set_attribute("member.id", member_id)

        cached = cache.get(question, locale, plan_tier)
        if cached is not None:
            root.set_attribute("cache.hit", True)
            obs.set_output(root, cached)
            return cached

        root.set_attribute("cache.hit", False)
        documents = retrieve.search(question, locale=locale, plan_tier=plan_tier, today=today)
        if not documents:
            result = {"answer": NO_POLICY, "citation": None, "documents": []}
            obs.set_output(root, result)
            return result

        chosen = documents[rank.best_index(documents, question)]

        facts: list[str] = []
        benefit = _wants_coverage(question)
        if benefit is not None:
            facts.append(f"Coverage table: {tools.coverage_lookup(benefit, plan_tier)}")
        money = _wants_conversion(question)
        if money is not None:
            try:
                facts.append(f"Converted: {tools.convert_currency(money[0], money[1])}")
            except tools.UnpricedCurrency as exc:
                facts.append(f"Conversion unavailable: {exc}")

        extracts = [doc["content"] for doc in documents] + facts
        text = llm.answer(question, extracts)

        result = {
            "answer": text,
            "citation": retrieve.citation(chosen),
            "documents": [doc["id"] for doc in documents],
        }
        cache.put(question, locale, plan_tier, result)
        obs.set_output(root, result)
        return result
