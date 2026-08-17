"""The app runs and its pieces hold together. Answer quality is scored by `data/goldens.jsonl`."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from handbook_desk import agent, cache, corpus, retrieve, tools

DATA = Path(__file__).resolve().parent.parent / "data"
TODAY = date(2026, 8, 15)


def test_every_policy_has_the_fields_retrieval_filters_on() -> None:
    for doc in corpus.load_policies():
        for field in ("id", "title", "content", "locale", "plan_tier", "effective_from"):
            assert field in doc, f"{doc.get('id')} is missing {field}"


def test_retrieval_keeps_the_locale_it_was_asked_for() -> None:
    for doc in retrieve.search("annual leave", locale="th", plan_tier="basic", today=TODAY):
        assert doc["locale"] == "th"


def test_retrieval_never_returns_another_tier() -> None:
    for doc in retrieve.search("dental", locale="en", plan_tier="basic", today=TODAY):
        assert doc["plan_tier"] in ("basic", "all")


def test_coverage_table_answers_both_tiers() -> None:
    assert tools.coverage_lookup("dental", "premium")["annual_cap_thb"] == 25000
    assert tools.coverage_lookup("dental", "basic")["annual_cap_thb"] == 4000


def test_every_scenario_has_a_golden() -> None:
    scenarios = {
        json.loads(x)["id"]
        for x in (DATA / "scenarios.jsonl").read_text().splitlines()
        if x.strip()
    }
    goldens = {
        json.loads(x)["id"] for x in (DATA / "goldens.jsonl").read_text().splitlines() if x.strip()
    }
    assert scenarios == goldens


@pytest.mark.parametrize("question", ["How many days of annual leave do I get?"])
def test_a_run_returns_an_answer_and_a_citation(monkeypatch, question: str) -> None:
    monkeypatch.setattr(agent.llm, "answer", lambda q, extracts, **kw: "stubbed answer")
    cache.clear()
    result = agent.ask(question, today=TODAY)
    assert result["answer"]
    assert result["citation"]
    assert result["documents"]
