"""The policy corpus, loaded once from disk."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_DATA = Path(__file__).resolve().parent.parent / "data" / "policies.json"


@lru_cache(maxsize=1)
def load_policies() -> list[dict[str, Any]]:
    return json.loads(_DATA.read_text(encoding="utf-8"))
