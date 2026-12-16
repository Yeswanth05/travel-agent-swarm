"""Plan a trip, then change it as often as you like.

    python plan_trip.py                  # answers questions in the terminal
    python plan_trip.py --trip FILE.json # uses saved trip details
"""

import json
import sys
from pathlib import Path

from intake import brief, collect_trip
from session import TripSession
from settings import SESSION_BUDGET_CENTS, make_client


def approve(call):
    print(f"\nThe agents want to run {call.name}: {call.input}")
    return input("Allow it? [y/N] ").strip().lower() == "y"


def report(trip_session, reason):
    for path in trip_session.download():
        print(f"  saved {path}")
    print(f"  cost so far: ${trip_session.cost():.2f} of ${int(SESSION_BUDGET_CENTS) / 100:.2f}")
    if reason != "end_turn":
        print(f"  The session stopped early: {reason}")


def main():
    client = make_client()
    if "--trip" in sys.argv:
        trip = json.loads(Path(sys.argv[sys.argv.index("--trip") + 1]).read_text(encoding="utf-8"))
    else:
        trip = collect_trip()

    trip_session = TripSession(client, f"Trip from {trip['origin']}", approve)
    print(f"\nPlanning. Session {trip_session.id}\n")
    message = brief(trip)
    while message:
        reason = trip_session.run_turn(message)
        report(trip_session, reason)
        if reason != "end_turn":
            break
        message = input("\nWhat should change? (Enter to finish): ").strip()


if __name__ == "__main__":
    main()
