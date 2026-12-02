"""Where the football data comes from: the live API-Football service, or a built-in demo league.

Every tool calls `get` here, so this is the only file that knows about
web addresses, keys, error formats and the demo switch.
"""
import os

import httpx

from scout import demo_data

BASE_URL = os.environ.get("API_FOOTBALL_BASE_URL", "https://v3.football.api-sports.io")

# "demo" uses the fictional league in demo_data.py; "live" calls API-Football.
MODE = os.environ.get("SCOUT_DATA", "demo")


class ApiFootballError(RuntimeError):
    """Raised when the key is missing or API-Football refuses a request."""


def set_mode(mode: str) -> None:
    global MODE
    if mode not in ("demo", "live"):
        raise ValueError("mode must be 'demo' or 'live'")
    MODE = mode


def get(path: str, params: dict) -> list:
    """Call one endpoint and return its `response` list."""
    if MODE == "demo":
        return demo_data.respond(path, params)
    key = os.environ.get("API_FOOTBALL_KEY")
    if not key:
        raise ApiFootballError(
            "API_FOOTBALL_KEY is not set. Add your key, or switch to the demo data."
        )
    reply = httpx.get(f"{BASE_URL}/{path}", params=params,
                      headers={"x-apisports-key": key}, timeout=20)
    reply.raise_for_status()
    data = reply.json()
    # API-Football reports problems inside a 200 reply: an empty list when all
    # is well, a dictionary of messages when something is wrong.
    if data.get("errors"):
        raise ApiFootballError(f"API-Football refused the request: {data['errors']}")
    return data.get("response", [])
