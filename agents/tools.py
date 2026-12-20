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


def check_policy(topic:str) -> str:
    """lookup internal delegation of authority and regulatirty complaince tools"""

    return search_policies_text(topic)


def calculate_financial(amount:float,
                        expected_annual_benefit:float,
                        project_years:int,
                        discount_rate:float = 0.10) -> str:
    """calculate exact DOA APPROVAL TIER, NPV (10% discount), ROI and Payback Period for a given project"""

    metrics = compute_financial_metrics(amount,
                                        expected_annual_benefit,
                                        project_years)

    doa_teir = get_doa_tier(amount)

    return json.dumps({"doa_tier": doa_teir, **metrics}, indent=2)


@tool
def web_search(query:str)-> str:
    """search the web for vendor reputation, SaaS compplance or marckting pricing"""

    try:
        from ddgs import DDGS   #DUCDUCO Search

        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))
        if not results:
            return "No results fount for query: " + query
        
        formatted = [{
            f"{r.get('item','result')} : {r.get('body','')} (URL: {r.get('url','')})" for r in results
        }]

        return "\n".join(formatted)
    
    except Exception as e:
        return f"Error during web search: {str(e)}"