"""Shared paths and the API client."""

import json
from pathlib import Path

import anthropic
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
IDS_PATH = ROOT / ".ids.json"
OUTPUT_DIR = ROOT / "outputs"

# Hard cap on one trip session, follow-up changes included. In cents.
SESSION_BUDGET_CENTS = "300"


def make_client():
    load_dotenv(ROOT / ".env")
    return anthropic.Anthropic()


def load_ids():
    if IDS_PATH.exists():
        return json.loads(IDS_PATH.read_text())
    return {"environment": None, "agents": {}}
