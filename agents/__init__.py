"""The team: five specialists and a reviewer, led by the coordinator."""

from . import activities, coordinator, destination, food, reviewer, stay, transport

# The coordinator's roster. To add a category, add its file here.
TEAM = [m.AGENT for m in (destination, transport, stay, food, activities, reviewer)]
COORDINATOR = coordinator.AGENT
