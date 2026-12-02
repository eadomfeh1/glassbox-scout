from scout import api, server


def test_demo_league_works_end_to_end(monkeypatch):
    monkeypatch.setattr(api, "MODE", "demo")
    league = server.find_leagues(country="anything")[0]
    assert league["current_season"] == 2026
    table = server.league_table(league["league_id"], 2026)
    assert table[0]["position"] == 1 and len(table) == 8
    top = server.top_scorers(league["league_id"], 2026, limit=3)
    assert top[0]["goals"] >= top[1]["goals"] >= top[2]["goals"]
    assert server.compare_players("Kofi Ansah", "Yaw Darko", 9001, 2026)["leader_by_metric"]["goals_per90"] == "Yaw Darko"


def test_guessed_league_ids_are_refused_with_a_hint(monkeypatch):
    import pytest
    from mcp.server.mcpserver.exceptions import ToolError
    monkeypatch.setattr(api, "MODE", "demo")
    with pytest.raises(ToolError, match="find_leagues"):
        server.top_scorers(1, 2022, limit=3)


def test_ranking_by_a_per90_rate(monkeypatch):
    monkeypatch.setattr(api, "MODE", "demo")
    top = server.top_scorers(9001, 2026, limit=3, sort_by="goals_per90")
    assert [p["name"] for p in top] == ["Yaw Darko", "Fiifi Quaye", "Kofi Ansah"]
    assert [p["goals_per90"] for p in top] == [0.98, 0.88, 0.84]
    by_goals = server.top_scorers(9001, 2026, limit=3)
    assert by_goals[0]["name"] == "Kofi Ansah"
