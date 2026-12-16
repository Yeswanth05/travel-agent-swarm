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
