"""Deterministic and external @tool functions used by worker agents."""

import json
from pathlib import Path
from language_core.tools import tool

from core.rules import compute_financial_metrics, get_doa_tier, evaluate_signoff_requirements

from infra.config import get_settings

MAX_WEWEB_SEARCH_CHARS = 1000


def load_policies(policies_path:Path | None = None) -> list[dict]:
    """load corporate policies from json file"""

    path = policies_path or get_settings().policies_path
    with open(path, "r") as f:
        return json.load(f)
    

def search_policies_text(
        topic:str, 
        policies: list[dict], policies_path:Path | None = None) -> str:
    """match topic query against policies.json and return readable clauses."""

    policies = load_policies(policies_path)
    tokens = {(word.strip(".,;:!?()[]{}\"'").lower()) for word in topic.split() if len(word) > 2}

    scored:list[tuple[int, dict]] = []
    for policy in policies:
        haystack = " ".join(
            [policy.get("topic", ""), policy.get("rules", "")," ".join(policy.get("clauses", []))]
        ).lower()
        hits = sum(1 for token in tokens if token in haystack)
        if hits > 0:
            scored.append((hits, policy))

    # Sort by score (descending) and return the top matches
    scored.sort(key=lambda pair: pair[0], reverse=True)

    top_items = [item for _, item in scored[:3] or policies[:3]]  # Return top 3 matches

    lines = [f"{policy['id']} {policy['topic']}: {policy['rules']} {' '.join(policy.get('clauses', []))}" for policy in top_items]

    return "\n".join(lines)
