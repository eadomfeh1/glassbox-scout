"""The scouting tools, served over MCP.

The same functions power two front doors: Claude Desktop (through MCP) and
the Glassbox Scout app (through agent.py, with a local model).

The MCP server. Each @server.tool() function becomes a tool an AI assistant can call.

The assistant reads each function's name, its typed arguments and its
docstring, and decides by itself when to call it. Clear docstrings are
therefore part of the product, not decoration.

Never print() in this file: in stdio mode, standard output carries the
conversation with the assistant, and stray text would corrupt it.
"""
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from scout import api
from scout.metrics import compare, summarise_player

server = MCPServer(
    name="glassbox-scout",
    instructions=(
        "Football scouting tools backed by live API-Football data. "
        "Call find_leagues first to get a league_id and its current_season; "
        "the other tools need both. Per-90 figures are computed by this server."
    ),
)


def _fetch(path: str, params: dict) -> list:
    """Call API-Football and turn its failures into messages the assistant can read."""
    try:
        return api.get(path, params)
    except api.ApiFootballError as err:
        raise ToolError(str(err)) from err


@server.tool()
def find_leagues(country: str = "", name: str = "") -> list[dict]:
    """Find football leagues by country (for example "Ghana") or by name (for example "Premier League").

    Returns each league's league_id and current_season, which the other tools need.
    """
    params = {}
    if country:
        params["country"] = country
    if name:
        params["search"] = name
    if not params:
        raise ToolError("Give a country, a league name, or both.")
    leagues = []
    for item in _fetch("leagues", params)[:15]:
        current = next((s["year"] for s in item.get("seasons", []) if s.get("current")), None)
        leagues.append({
            "league_id": item["league"]["id"],
            "name": item["league"]["name"],
            "type": item["league"].get("type"),
            "country": item["country"]["name"],
            "current_season": current,
        })
    return leagues


@server.tool()
def league_table(league_id: int, season: int) -> list[dict]:
    """The current league table: position, team, played, won, drawn, lost, goal difference, points and recent form."""
    items = _fetch("standings", {"league": league_id, "season": season})
    if not items:
        raise ToolError(f"No table for league {league_id}, season {season}. "
                        "Call find_leagues to get the right league_id and current_season.")
    rows = []
    for item in items:
        for group in item["league"]["standings"]:
            for row in group:
                rows.append({
                    "group": row.get("group"),
                    "position": row["rank"],
                    "team": row["team"]["name"],
                    "played": row["all"]["played"],
                    "won": row["all"]["win"],
                    "drawn": row["all"]["draw"],
                    "lost": row["all"]["lose"],
                    "goal_difference": row["goalsDiff"],
                    "points": row["points"],
                    "form": row.get("form"),
                })
    return rows


SORTABLE = ["goals", "assists", "goals_per90", "assists_per90", "goal_contributions_per90",
            "shots_on_target_per90", "key_passes_per90", "average_rating"]


@server.tool()
def top_scorers(league_id: int, season: int, limit: int = 10, sort_by: str = "goals",
                min_minutes: int = 0) -> list[dict]:
    """The league's top scorers, each with per-90 output (goals, assists, key passes) and average rating.

    To rank players by a rate rather than by total goals, set sort_by, for example
    sort_by="goals_per90". Options: goals, assists, goals_per90, assists_per90,
    goal_contributions_per90, shots_on_target_per90, key_passes_per90, average_rating.
    min_minutes leaves out players with little playing time. Leave it at 0 unless the user
    asks to exclude players with few minutes.
    The pool is the league's top scorers by goals (up to 20 players).
    """
    if sort_by not in SORTABLE:
        raise ToolError(f"sort_by must be one of: {', '.join(SORTABLE)}")
    items = _fetch("players/topscorers", {"league": league_id, "season": season})
    if not items:
        raise ToolError(f"No scorers for league {league_id}, season {season}. "
                        "Call find_leagues to get the right league_id and current_season.")
    players = [p for p in (summarise_player(item) for item in items) if p["minutes"] >= min_minutes]
    players.sort(key=lambda p: p.get(sort_by) or 0, reverse=True)
    return players[:limit]


@server.tool()
def player_profile(name: str, league_id: int, season: int) -> list[dict]:
    """Look up players by name within one league and season. The name needs at least 4 letters.

    Returns every match, so check the team and age if several players share a name.
    """
    if len(name.strip()) < 4:
        raise ToolError("API-Football needs at least 4 letters to search for a player.")
    items = _fetch("players", {"search": name.strip(), "league": league_id, "season": season})
    if not items:
        raise ToolError(f"No player matching '{name}' in league {league_id}, season {season}.")
    return [summarise_player(item) for item in items]


@server.tool()
def compare_players(name_a: str, name_b: str, league_id: int, season: int) -> dict:
    """Compare two players from the same league and season on per-90 output and rating.

    Uses the first search match for each name, so give full names where you can.
    """
    a = player_profile(name_a, league_id, season)[0]
    b = player_profile(name_b, league_id, season)[0]
    return compare(a, b)


@server.tool()
def upcoming_fixtures(league_id: int, count: int = 10) -> list[dict]:
    """The league's next fixtures: date (UTC), round, home team, away team and venue."""
    items = _fetch("fixtures", {"league": league_id, "next": max(1, min(count, 30))})
    return [{
        "date_utc": item["fixture"]["date"],
        "round": item["league"].get("round"),
        "home": item["teams"]["home"]["name"],
        "away": item["teams"]["away"]["name"],
        "venue": (item["fixture"].get("venue") or {}).get("name"),
    } for item in items]


@server.prompt()
def scouting_report(player_name: str, league: str) -> str:
    """A ready-made instruction for a structured scouting report on one player."""
    return (
        f"Write a scouting report on {player_name}, who plays in {league}.\n"
        "1. Use find_leagues to get the league_id and current_season.\n"
        "2. Use player_profile to get the player's numbers.\n"
        "3. Use top_scorers to see how those numbers compare with the league's best.\n"
        "Structure the report as: Profile; Output per 90 minutes; How they compare; "
        "Strengths the numbers suggest; Questions a scout should check by watching video.\n"
        "Every number must come from the tools. If a figure is missing, say so."
    )


def main() -> None:
    server.run()  # stdio: the assistant starts this process and talks to it


if __name__ == "__main__":
    main()
