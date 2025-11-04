# ai_service.py
from datetime import date
from statistics import mean, pstdev
from math import sqrt

LEAD_TIME_DAYS = 21       # you can tweak later or pull from config
SAFETY_Z = 1.0            # ~84% service level
MIN_HISTORY_ORDERS = 3    # minimum number of orders needed

def compute_client_metrics(purchases):
    """Compute TTB metrics from a list of purchases.
    purchases: list of dicts with keys {date: datetime.date, qty: float}
    Returns a dict with metrics or just flags if insufficient history.
    """
    if not purchases or len(purchases) < MIN_HISTORY_ORDERS:
        return {"flags": {"low_history": True}}

    # Ensure sorted by date
    purchases = sorted(purchases, key=lambda p: p["date"])
    dates = [p["date"] for p in purchases]
    qtys  = [float(p["qty"]) for p in purchases]

    # consecutive intervals in days (ignore zero/negative gaps)
    intervals = []
    for i in range(1, len(dates)):
        delta = (dates[i] - dates[i-1]).days
        if delta > 0:
            intervals.append(delta)

    if not intervals:
        return {"flags": {"low_history": True}}

    ipi_days = mean(intervals)
    ipi_std  = pstdev(intervals) if len(intervals) > 1 else 0.0

    span_days = max(1, (dates[-1] - dates[0]).days)
    total_qty = sum(qtys)
    consumption_per_day = total_qty / span_days

    last_date = dates[-1]
    last_qty  = qtys[-1]
    days_since_last = (date.today() - last_date).days
    virtual_inventory = max(0.0, last_qty - consumption_per_day * days_since_last)

    demand_L = consumption_per_day * LEAD_TIME_DAYS

    # If we have variability in intervals, use it;
    # otherwise apply a conservative 0.25 factor as a cushion.
    variability_factor = consumption_per_day if ipi_std > 0 else (0.25 * consumption_per_day)
    safety_stock = SAFETY_Z * sqrt(LEAD_TIME_DAYS) * variability_factor

    reorder_point = max(0.0, demand_L + safety_stock)

    def ttb_score(vi, rp):
        if rp <= 0: return 0
        ratio = vi / rp
        # higher score means more urgent
        score = round(max(0, min(100, (1 - ratio) * 120)))
        return score

    score = ttb_score(virtual_inventory, reorder_point)

    flags = {}
    if virtual_inventory <= reorder_point:
        flags["due_now"] = True
    elif virtual_inventory <= reorder_point * 1.25:
        flags["attention_window"] = True

    return {
        "ipi_days": ipi_days,
        "ipi_std": ipi_std,
        "consumption_per_day": consumption_per_day,
        "virtual_inventory": virtual_inventory,
        "reorder_point": reorder_point,
        "score": score,
        "flags": flags,
    }
