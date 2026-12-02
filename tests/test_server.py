"""Check the server's tools without touching the internet, by swapping in fake API replies."""
import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from scout import api, server


def run(coro):
    return asyncio.run(coro)


def test_all_tools_are_registered():
    names = {tool.name for tool in run(server.server.list_tools())}
    assert names == {"find_leagues", "league_table", "top_scorers",
                     "player_profile", "compare_players", "upcoming_fixtures"}


def test_find_leagues_returns_id_and_current_season(monkeypatch):
    fake = [{"league": {"id": 999, "name": "Test League", "type": "League"},
             "country": {"name": "Ghana"},
             "seasons": [{"year": 2025, "current": False}, {"year": 2026, "current": True}]}]
    monkeypatch.setattr(api, "get", lambda path, params: fake)
    assert server.find_leagues(country="Ghana") == [{
        "league_id": 999, "name": "Test League", "type": "League",
        "country": "Ghana", "current_season": 2026}]


def test_short_player_names_are_refused_before_calling_the_api(monkeypatch):
    monkeypatch.setattr(api, "get", lambda path, params: pytest.fail("API should not be called"))
    with pytest.raises(ToolError):
        server.player_profile("Ab", 999, 2026)


def test_missing_key_becomes_a_readable_tool_error(monkeypatch):
    monkeypatch.setattr(api, "MODE", "live")
    monkeypatch.delenv("API_FOOTBALL_KEY", raising=False)
    with pytest.raises(ToolError, match="API_FOOTBALL_KEY"):
        server.league_table(999, 2026)
