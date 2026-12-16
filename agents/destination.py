from .common import specialist

AGENT = specialist(
    "destination",
    "Destination Specialist",
    "Suggests destinations when the traveller has none, and profiles a chosen one: best areas, "
    "getting a feel for the season, and anything that affects the whole trip.",
    """If the brief says the destination is open, propose three places that fit the budget, dates,
group ages and interests, and name the one you would pick. If a destination is given, do not
replace it: describe its best areas for this group and what to expect on those dates.""",
)
