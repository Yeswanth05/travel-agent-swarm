"""Plan the sample trips and score them. Each trip is a real, billed session.

    python -m evals.run_evals family      # one trip
    python -m evals.run_evals             # all of them
    python -m evals.run_evals --judge     # also grade quality with a model (small extra cost)
"""

import json
import sys
import time
from pathlib import Path

from agents import TEAM
from evals.checks import check
from evals.judge import judge, report
from intake import brief
from session import TripSession
from settings import make_client

TRIPS = Path(__file__).parent / "trips"


def main():
    judged = "--judge" in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith("--")] or sorted(p.stem for p in TRIPS.glob("*.json"))
    client = make_client()
    failed = 0
    for name in names:
        trip = json.loads((TRIPS / f"{name}.json").read_text(encoding="utf-8"))
        print(f"\n=== {name} ===")
        trip_session = TripSession(client, f"eval: {name}")
        started = time.monotonic()
        reason = trip_session.run_turn(brief(trip))
        seconds = time.monotonic() - started
        files = {p.name: p for p in trip_session.download()}
        try:
            results = check(json.loads(files["plan.json"].read_text(encoding="utf-8")), trip)
        except (KeyError, ValueError, TypeError, AttributeError) as error:
            results = {f"readable plan.json ({type(error).__name__})": False}
        results["finished normally"] = reason == "end_turn"
        results["word file written"] = "itinerary.docx" in files
        results["all agents used"] = len(set(trip_session.threads_started)) == len(TEAM)
        for label, passed in results.items():
            print(f"  {'PASS' if passed else 'FAIL'}  {label}")
        failed += sum(not passed for passed in results.values())
        if judged and "plan.json" in files:
            print("  model-graded quality:")
            try:
                failed += report(*judge(client, trip, json.loads(
                    files["plan.json"].read_text(encoding="utf-8"))))
            except (ValueError, KeyError, AttributeError) as error:
                failed += 1
                print(f"  FAIL  judge reply unreadable ({type(error).__name__})")
        print(f"  time: {seconds / 60:.1f} min   cost: ${trip_session.cost():.2f}   session: {trip_session.id}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
