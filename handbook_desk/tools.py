"""Small deterministic tools the agent calls alongside retrieval."""

from __future__ import annotations

from typing import Any

from handbook_desk import obs

#: What the model is told it may call. `coverage_lookup` declares `plan_tier` required because
#: the two tiers pay out very differently and there is no safe guess between them.
TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "coverage_lookup",
        "description": "Reimbursement limits for a benefit under a member's plan.",
        "parameters": {
            "type": "object",
            "properties": {
                "benefit": {"type": "string", "enum": ["dental", "optical", "physio"]},
                "plan_tier": {"type": "string", "enum": ["basic", "premium"]},
            },
            "required": ["benefit", "plan_tier"],
        },
    },
    {
        "name": "convert_currency",
        "description": "Convert an amount into THB at the handbook's fixed rates.",
        "parameters": {
            "type": "object",
            "properties": {
                "amount": {"type": "string"},
                "currency": {"type": "string"},
            },
            "required": ["amount", "currency"],
        },
    },
]

_COVERAGE = {
    ("dental", "basic"): {"percent": 50, "annual_cap_thb": 4000},
    ("dental", "premium"): {"percent": 80, "annual_cap_thb": 25000},
    ("optical", "basic"): {"percent": 50, "annual_cap_thb": 2500},
    ("optical", "premium"): {"percent": 80, "annual_cap_thb": 9000},
    ("physio", "basic"): {"percent": 60, "annual_cap_thb": 6000},
    ("physio", "premium"): {"percent": 90, "annual_cap_thb": 30000},
}

#: THB per unit. The handbook fixes these once a year so a claim is reproducible.
_RATES = {"THB": 1.0, "USD": 36.5, "EUR": 39.8, "GBP": 46.2, "SGD": 27.1, "JPY": 0.24}


class UnpricedCurrency(ValueError):
    """The handbook fixes no rate for this currency, so no conversion is defensible."""


def parse_money(raw: str) -> float:
    """The numeric part of an amount as a receipt writes it."""
    cleaned = raw.strip().replace("THB", "").replace("$", "").replace(",", "").strip()
    return float(cleaned)


def coverage_lookup(benefit: str, plan_tier: str = "basic") -> dict[str, Any]:
    """Reimbursement limits for `benefit` under `plan_tier`."""
    args = {"benefit": benefit, "plan_tier": plan_tier}
    with obs.span("coverage_lookup", "TOOL", **{"input.value": args}) as sp:
        sp.set_attribute("tool.name", "coverage_lookup")
        result = _COVERAGE.get((benefit, plan_tier))
        if result is None:
            raise KeyError(f"no coverage table for {benefit!r} on the {plan_tier!r} plan")
        obs.set_output(sp, result)
        return result


def convert_currency(amount: str, currency: str) -> dict[str, Any]:
    """`amount` in `currency`, expressed in THB."""
    args = {"amount": amount, "currency": currency}
    with obs.span("convert_currency", "TOOL", **{"input.value": args}) as sp:
        sp.set_attribute("tool.name", "convert_currency")
        value = parse_money(amount)
        rate = _RATES.get(currency.upper())
        if rate is None:
            raise UnpricedCurrency(
                f"the handbook fixes no rate for {currency.upper()!r}; "
                "convert it manually and attach the rate you used"
            )
        result = {"thb": round(value * rate, 2), "rate": rate}
        obs.set_output(sp, result)
        return result
