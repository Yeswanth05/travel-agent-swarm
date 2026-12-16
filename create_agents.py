"""Create the environment and agents once, or update them after you edit a prompt.

    python create_agents.py --dry-run   # show what would be sent, no API calls
    python create_agents.py
"""

import json
import sys

from agents import COORDINATOR, TEAM
from settings import IDS_PATH, load_ids, make_client


def config(agent, roster_ids=None):
    body = {k: v for k, v in agent.items() if k != "key"}
    if roster_ids is not None:
        body["multiagent"] = {
            "type": "multiagent_20261001",
            "subagents": {
                "type": "enabled",
                "predefined_agents": roster_ids,
                "inline_agents": {"type": "disabled"},
            },
            # A small fixed team does not need workflow runs, and they add cost.
            "workflows": {"type": "disabled"},
        }
    return body


def save(ids):
    IDS_PATH.write_text(json.dumps(ids, indent=2))


def upsert(client, ids, key, body):
    agent_id = ids["agents"].get(key)
    if agent_id:
        current = client.beta.agents.retrieve(agent_id)
        client.beta.agents.update(agent_id, version=current.version, **body)
        print(f"  updated  {body['name']}")
    else:
        ids["agents"][key] = client.beta.agents.create(**body).id
        save(ids)
        print(f"  created  {body['name']}")


def main():
    if "--dry-run" in sys.argv:
        for agent in TEAM:
            print(json.dumps(config(agent), indent=2))
        print(json.dumps(config(COORDINATOR, [f"<id of {a['key']}>" for a in TEAM]), indent=2))
        return

    client = make_client()
    ids = load_ids()

    if not ids.get("environment"):
        environment = client.beta.environments.create(
            name="travel-agent-swarm",
            # Web research cannot list its sites in advance. Nothing secret is put in the sandbox.
            config={"type": "cloud", "networking": {"type": "unrestricted"}},
        )
        ids["environment"] = environment.id
        save(ids)
        print("  created  environment")

    for agent in TEAM:
        upsert(client, ids, agent["key"], config(agent))
    roster = [ids["agents"][agent["key"]] for agent in TEAM]
    upsert(client, ids, COORDINATOR["key"], config(COORDINATOR, roster))
    print("Done. Next: python plan_trip.py")


if __name__ == "__main__":
    main()
