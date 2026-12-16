"""Ask for the trip details in the terminal. No model calls."""

from datetime import date, timedelta

from agents.common import AGE_GROUPS


def ask(question, default=None, parse=str):
    """Ask until the answer parses. Enter takes the default."""
    while True:
        hint = f" [{default}]" if default is not None else ""
        answer = input(f"{question}{hint}: ").strip() or ("" if default is None else str(default))
        if not answer:
            print("  Please enter an answer.")
            continue
        try:
            return parse(answer)
        except ValueError as error:
            print(f"  {error}")


def positive_number(text):
    value = float(text.replace(",", ""))
    if not value > 0:
        raise ValueError("Enter a number above zero.")
    return value


def head_count(text):
    value = int(text)
    if value < 0:
        raise ValueError("Enter 0 or more.")
    return value


def currency_code(text):
    if len(text) != 3 or not text.isalpha():
        raise ValueError("Use a three-letter code such as USD or INR.")
    return text.upper()


# Starting values for the web form (and a sensible example). The user overwrites them.
DEFAULT_TRIP = {
    "origin": "London", "destination": "Barcelona",
    "start_date": "2027-04-05", "end_date": "2027-04-08",
    "currency": "GBP", "budget": 2500,
    "travellers": {"infants": 0, "children": 2, "teens": 0, "adults": 2, "seniors": 0},
    "transport_preference": "no preference", "stay_preference": "apartment",
    "diet": "one child has a peanut allergy", "interests": "beaches, hands-on museums",
    "pace": "relaxed",
}


def validate_trip(data):
    """Clean trip details from the web form. Raises ValueError with a readable message."""
    text = lambda key: str(data.get(key, "")).strip()
    for key, label in (("origin", "Origin"), ("destination", "Destination")):
        if not text(key):
            raise ValueError(f"{label} is required (use 'suggest' to let the agents pick).")
    try:
        start, end = date.fromisoformat(text("start_date")), date.fromisoformat(text("end_date"))
    except ValueError:
        raise ValueError("Enter both dates.")
    if end < start:
        raise ValueError("The end date is before the start date.")
    travellers = {g: head_count(str(data.get("travellers", {}).get(g) or 0)) for g in AGE_GROUPS}
    if not sum(travellers.values()):
        raise ValueError("Add at least one traveller.")
    return {
        "origin": text("origin"), "destination": text("destination"),
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "currency": currency_code(text("currency")),
        "budget": positive_number(text("budget") or "0"),
        "travellers": travellers,
        "transport_preference": text("transport_preference") or "no preference",
        "stay_preference": text("stay_preference") or "no preference",
        "diet": text("diet") or "none", "interests": text("interests") or "a mix",
        "pace": text("pace") or "balanced",
    }


def collect_trip():
    trip = {
        "origin": ask("Where are you travelling from?"),
        "destination": ask("Destination, or 'suggest' if undecided", "suggest"),
        "start_date": ask("Start date (YYYY-MM-DD)", parse=date.fromisoformat),
    }
    while True:
        end = ask("End date (YYYY-MM-DD)", parse=date.fromisoformat)
        if end >= trip["start_date"]:
            break
        print("  The end date is before the start date.")
    trip["start_date"], trip["end_date"] = trip["start_date"].isoformat(), end.isoformat()

    trip["currency"] = ask("Currency", "USD", currency_code)
    trip["budget"] = ask("Total budget for the whole group", parse=positive_number)

    while True:
        travellers = {
            group: ask(f"How many {group} ({ages})", 0, head_count)
            for group, ages in AGE_GROUPS.items()
        }
        if sum(travellers.values()):
            break
        print("  Add at least one traveller.")
    trip["travellers"] = travellers

    trip["transport_preference"] = ask("Transport preference", "no preference")
    trip["stay_preference"] = ask("Stay preference (hotel, apartment, ...)", "no preference")
    trip["diet"] = ask("Dietary needs or allergies", "none")
    trip["interests"] = ask("Interests", "a mix")
    trip["pace"] = ask("Pace (relaxed, balanced, packed)", "balanced")
    return trip


def trip_dates(trip):
    start, end = date.fromisoformat(trip["start_date"]), date.fromisoformat(trip["end_date"])
    return [(start + timedelta(days=n)).isoformat() for n in range((end - start).days + 1)]


def brief(trip):
    group = ", ".join(
        f"{count} {name} ({AGE_GROUPS[name]})" for name, count in trip["travellers"].items() if count
    )
    destination = trip["destination"]
    if destination.lower() == "suggest":
        destination = "open, please suggest one"
    return "\n".join([
        "TRIP BRIEF",
        f"From: {trip['origin']}",
        f"Destination: {destination}",
        f"Dates: {trip['start_date']} to {trip['end_date']} ({len(trip_dates(trip))} days)",
        f"Budget: {trip['budget']:g} {trip['currency']} in total for the whole group",
        f"Travellers: {group}",
        f"Transport preference: {trip['transport_preference']}",
        f"Stay preference: {trip['stay_preference']}",
        f"Dietary needs: {trip['diet']}",
        f"Interests: {trip['interests']}",
        f"Pace: {trip['pace']}",
    ])
