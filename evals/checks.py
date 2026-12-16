"""Checks on plan.json that need no model."""

from intake import trip_dates

SECTIONS = ("destination", "transport", "stay", "food", "activities")


def check(plan, trip):
    """Return {check name: passed}."""
    costs = plan.get("costs") or {}
    total = plan.get("total_estimated_cost")
    sections = plan.get("sections") or {}
    notes = plan.get("age_group_notes") or {}
    days = plan.get("days") or []
    sources = plan.get("sources") or []
    wanted = trip["destination"].lower()
    numeric = isinstance(total, (int, float)) and all(
        isinstance(v, (int, float)) for v in costs.values())
    return {
        "destination kept": wanted == "suggest"
        or wanted.split(",")[0] in str(plan.get("destination", "")).lower(),
        "currency matches": plan.get("currency") == trip["currency"],
        "costs add up": numeric and bool(costs) and abs(sum(costs.values()) - total) <= 1,
        "within budget": numeric and 0 < total <= trip["budget"],
        "every date planned": [d.get("date") for d in days] == trip_dates(trip)
        and all(d.get("plan") for d in days),
        "all sections filled": all(sections.get(name) for name in SECTIONS),
        "each age group covered": all(
            notes.get(group) for group, count in trip["travellers"].items() if count),
        "sources cited": len(sources) >= 3
        and all(str(s).startswith(("http://", "https://")) for s in sources),
    }
