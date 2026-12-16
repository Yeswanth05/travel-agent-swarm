from .common import specialist

AGENT = specialist(
    "food",
    "Food Specialist",
    "Finds where and what to eat, respecting dietary needs and suiting every age in the group.",
    """Recommend places and local dishes. Treat stated allergies and dietary rules as hard limits,
and say plainly when you could not confirm a place can meet them. Estimate food cost per day
and for the whole trip.""",
)
