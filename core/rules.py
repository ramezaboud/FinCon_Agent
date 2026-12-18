""" Deterministic corporate rules.

keeping business rules and thresholds in pure python, therefore they cannot be hullucinated and can be tested in milliseconds.

"""
DOA_CONTROLER_THRESHOLD = 25000.0
DOA_CFO_THRESHOLD = 100000.0
DEFAULT_DISCOUNT_THRESHOLD = 0.10
MAX_PAYBACK_MONTHS = 24.0
MIN_ROI_PERCENT = 0.201


def get_doa_tier(amount:float) -> str:
    """return the corporate delegation of authority approval tier"""

    if amount <= DOA_CONTROLER_THRESHOLD:
        return "tier 1 - Department manager"
    elif amount <= DOA_CFO_THRESHOLD:
        return "tier 2 - Chief Financial Officer"
    else:
        return "tier 3 - Chief Executive Officer, investment committee"


def compute_financial_metrics(
        amount: float,
        expected_annual_benefit: float,
        project_years: int,
        discount_rate: float = DEFAULT_DISCOUNT_THRESHOLD
) -> dict[str, float | bool | None]:
    """calculate total benefit, net benefit, ROI, payback monthes and npv for proposal"""

    total_benefit = expected_annual_benefit * project_years
    net_benefit = total_benefit - amount
    roi = (net_benefit / amount) * 100 if amount != 0 else None

    if expected_annual_benefit >0:
        payback_months = amount / (expected_annual_benefit * 12)
    else:
        payback_months = None

    npv = -amount + sum(expected_annual_benefit / ((1 + discount_rate) ** year) for year in range(1, project_years + 1))

    return {
        "total_cost": amount,
        "total_benefit": total_benefit,
        "net_benefit": net_benefit,
        "roi": roi,
        "payback_months": payback_months,
        "npv": npv
    }


def evaluate_signoff_requirements(
        amount: float,
        decision: str,
        risk_level: str) -> tuple[str, bool]:
    """detemine deterministic signoff requirement based on amount, decision and risk level"""

    reason:list[str] = []

    if amount > DOA_CFO_THRESHOLD:
        reason.append("Amount exceeds CFO threshold")

    if risk_level.lower() == "high":
        reason.append("risk level assessed as high")

    if decision.lower() in ("reject", "decline"):
        reason.append(f"decision is {decision.lower()}")

    if not reason:
        return False, "within policy bounds; standard manager approval applies"
    return True, "; ".join(reason)