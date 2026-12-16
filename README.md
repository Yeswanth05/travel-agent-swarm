# Travel agent swarm

A travel planner built on Claude Managed Agents. It asks for your trip details, has specialists
research them at the same time, has a reviewer check the draft, and writes a Word itinerary.

| Agent | Model | Does |
|---|---|---|
| Coordinator | Claude Opus 5.5 | delegates, combines, writes `itinerary.docx` and `plan.json` |
| Destination, Transport, Stay, Food, Activities | Claude Haiku 5.5 | web research |
| Reviewer | Claude Sonnet 5.5 | checks budget, dates, travel time, age suitability |

## Setup

```powershell
uv venv
uv pip install -r requirements.txt
```

Create a file named `.env` with `ANTHROPIC_API_KEY=your-key`. Git ignores it. Then:

```powershell
.venv\Scripts\python create_agents.py
.venv\Scripts\python plan_trip.py
```

Run `create_agents.py` again after editing anything in `agents/`.

## Cost and data

Managed Agents is in beta. It bills tokens, web searches and session running time, and each trip
session is capped at $3 (`SESSION_BUDGET_CENTS` in `settings.py`). Sessions, including the trip
details you enter, are kept by Anthropic until you delete them. The sandbox has unrestricted
network access so the agents can research; do not put files or secrets into it.

## Tests

```powershell
.venv\Scripts\python -m evals.run_evals family   # one billed session
.venv\Scripts\python -m evals.run_evals          # all three
```

## Add a category

Copy `agents/food.py`, edit it, and add it to `TEAM` in `agents/__init__.py`. Then add its
section to the coordinator prompt and to `SECTIONS` in `evals/checks.py`.

Started from [rosscrooke/specialist-swarm](https://github.com/rosscrooke/specialist-swarm).
