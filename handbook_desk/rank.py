"""Pick which retrieved document the answer should cite.

Retrieval ranks on term overlap, which is good at finding the right *area* of the handbook and
bad at choosing between two documents in it. This re-ranks the shortlist on specificity — a
document whose title the question names outright beats one that merely shares vocabulary.
"""

from __future__ import annotations

from typing import Any

from handbook_desk import obs


def _specificity(document: dict[str, Any], question: str) -> float:
    """How directly this document answers the question, 0..1."""
    q = question.lower()
    title_words = [w for w in document["title"].lower().split() if len(w) > 3]
    # Stems, not whole words: a handbook says "claims" where the question says "claim".
    named = sum(1 for w in title_words if w[:5] in q)
    title_hit = named / len(title_words) if title_words else 0.0
    # A shorter section is more likely to be the specific rule rather than the preamble.
    brevity = 1.0 / (1.0 + len(document["content"]) / 500.0)
    return 0.8 * title_hit + 0.2 * brevity


def best_index(documents: list[dict[str, Any]], question: str) -> int:
    """Index of the document the answer should cite."""
    if not documents:
        raise ValueError("no documents to rank")

    with obs.span("rank_documents", "TOOL", **{"input.value": question}) as sp:
        # Rank the POSITIONS, so what comes back indexes the list the caller passed in.
        order = sorted(
            range(len(documents)),
            key=lambda i: _specificity(documents[i], question),
            reverse=True,
        )
        index = order[0]
        chosen = documents[index]
        ranked = [documents[i] for i in order]

        obs.set_output(sp, {"chosen_id": chosen["id"], "index": index})
        sp.set_attribute("rank.candidates", obs.as_text([d["id"] for d in documents]))
        sp.set_attribute("rank.order", obs.as_text([d["id"] for d in ranked]))
        return index
