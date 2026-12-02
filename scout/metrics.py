"""Turn raw API-Football player records into scouting numbers.

API-Football gives season totals. Scouts compare players per 90 minutes,
so a substitute with 600 minutes can be judged fairly against a starter
with 2,000. That conversion is the main job of this file.
"""


def _get(record: dict, *keys):
    """Walk nested dictionaries safely: _get(s, "goals", "total")."""
    for key in keys:
        if not isinstance(record, dict):
            return None
        record = record.get(key)
    return record


def _num(value) -> float:
    """API-Football uses None for 'no data' and strings for ratings."""
    if value in (None, ""):
        return 0.0
    return float(value)


def per90(value: float, minutes: float) -> float:
    """Scale a season total to a rate per 90 minutes played."""
    if minutes <= 0:
        return 0.0
    return round(value * 90 / minutes, 2)


def summarise_player(item: dict) -> dict:
    """Combine every competition in a player's record into one summary."""
    player = item.get("player", {})
    stats = item.get("statistics") or []

    def total(*keys):
        return sum(_num(_get(s, *keys)) for s in stats)

    minutes = total("games", "minutes")
    goals = total("goals", "total")
    assists = total("goals", "assists")
    key_passes = total("passes", "key")

    # Average rating, weighted by the minutes behind each rating.
    rated = [(_num(_get(s, "games", "rating")), _num(_get(s, "games", "minutes"))) for s in stats]
    rated_minutes = sum(m for r, m in rated if r > 0)
    rating = round(sum(r * m for r, m in rated if r > 0) / rated_minutes, 2) if rated_minutes else None

    teams = sorted({_get(s, "team", "name") for s in stats if _get(s, "team", "name")})
    positions = [p for p in (_get(s, "games", "position") for s in stats) if p]

    return {
        "name": player.get("name"),
        "age": player.get("age"),
        "nationality": player.get("nationality"),
        "position": positions[0] if positions else None,
        "teams": teams,
        "appearances": int(total("games", "appearences")),  # API-Football's own spelling
        "minutes": int(minutes),
        "goals": int(goals),
        "assists": int(assists),
        "goals_per90": per90(goals, minutes),
        "assists_per90": per90(assists, minutes),
        "goal_contributions_per90": per90(goals + assists, minutes),
        "shots_on_target": int(total("shots", "on")),
        "shots_on_target_per90": per90(total("shots", "on"), minutes),
        "key_passes_per90": per90(key_passes, minutes),
        "average_rating": rating,
    }


COMPARED = ["goals_per90", "assists_per90", "goal_contributions_per90", "shots_on_target_per90",
            "key_passes_per90", "average_rating"]


def compare(a: dict, b: dict) -> dict:
    """Say who leads on each per-90 measure. Equal values are a tie."""
    leaders = {}
    for metric in COMPARED:
        va, vb = a.get(metric) or 0, b.get(metric) or 0
        leaders[metric] = a["name"] if va > vb else b["name"] if vb > va else "tie"
    return {"player_a": a, "player_b": b, "leader_by_metric": leaders}
