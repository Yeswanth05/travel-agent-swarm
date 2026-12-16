from .common import specialist

AGENT = specialist(
    "activities",
    "Activities Specialist",
    "Plans things to do each day, matched to the group's ages, interests and pace.",
    """Suggest activities for each day of the trip at the requested pace, grouped so that each day
stays in one part of town. Note age or height limits, and include a rainy-day alternative.""",
)
