"""Retrieval over the policy corpus: keyword match, then filter by locale, tier and date."""

from __future__ import annotations

from datetime import date
from typing import Any

from handbook_desk import obs
from handbook_desk.corpus import load_policies

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "can",
        "do",
        "does",
        "for",
        "get",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "many",
        "much",
        "my",
        "of",
        "on",
        "or",
        "the",
        "to",
        "we",
        "what",
        "when",
        "which",
        "who",
        "why",
        "with",
        "you",
    }
)


def _iso(raw: str) -> str:
    """`2026-3-1` as `2026-03-01`. The handbook is edited by hand and both forms appear."""
    year, month, day = raw.split("-")
    return f"{year}-{int(month):02d}-{int(day):02d}"


def _terms(question: str) -> set[str]:
    words = {w.strip("?.,!;:'\"").lower() for w in question.split()}
    return {w for w in words if w and w not in _STOPWORDS}


def _score(document: dict[str, Any], terms: set[str]) -> float:
    haystack = f"{document['title']} {document['content']}".lower()
    hits = sum(1 for term in terms if term in haystack)
    return hits / len(terms) if terms else 0.0


def _in_effect(document: dict[str, Any], today: date) -> bool:
    """Parsed, not compared as text: the handbook is hand-edited and "2026-3-1" sorts
    after "2026-08-15" as a string while landing months earlier as a date."""
    return date.fromisoformat(_iso(document["effective_from"])) <= today


def search(
    question: str,
    *,
    locale: str = "en",
    plan_tier: str = "basic",
    today: date | None = None,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Documents relevant to `question`, best first.

    Filters before scoring: a document for another locale or another plan tier is not a weaker
    answer, it is the wrong answer.
    """
    today = today or date.today()
    terms = _terms(question)

    with obs.span("retrieve_policies", "RETRIEVER", **{"input.value": question}) as sp:
        sp.set_attribute("retrieval.locale", locale)
        sp.set_attribute("retrieval.plan_tier", plan_tier)

        candidates = [
            doc
            for doc in load_policies()
            if doc["locale"] == locale
            and doc["plan_tier"] in (plan_tier, "all")
            and _in_effect(doc, today)
        ]
        scored = [dict(doc, score=_score(doc, terms)) for doc in candidates]
        hits = sorted(
            (doc for doc in scored if doc["score"] > 0),
            key=lambda d: d["score"],
            reverse=True,
        )[:limit]

        obs.set_documents(sp, hits)
        sp.set_attribute("retrieval.document_count", len(hits))
        obs.set_output(sp, [{"id": d["id"], "score": round(d["score"], 3)} for d in hits])
        return hits


def citation(document: dict[str, Any]) -> str:
    """A human-readable pointer back into the handbook."""
    section = document.get("section")
    marked = f" §{section}" if section else ""
    return f"{document['title']}{marked} ({document['id']})"
