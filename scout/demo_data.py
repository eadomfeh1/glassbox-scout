"""A small FICTIONAL league, shaped exactly like API-Football's replies.

It lets anyone try Glassbox Scout without an API key. Every club, player
and number here is invented for demonstration.
"""
LEAGUE_ID = 9001
SEASON = 2026
LEAGUE = {"league": {"id": LEAGUE_ID, "name": "Pitchside Demo League (fictional)", "type": "League"},
          "country": {"name": "Demo"}, "seasons": [{"year": 2025, "current": False}, {"year": SEASON, "current": True}]}

# name, age, club, position, appearances, minutes, goals, assists, shots on target, key passes, rating
_PLAYERS = [
    ("Kofi Ansah", 21, "Ridge City", "Attacker", 14, 1180, 11, 3, 24, 14, "7.42"),
    ("Yaw Darko", 19, "Savannah Rovers", "Attacker", 13, 640, 7, 2, 15, 9, "7.18"),
    ("Kwame Boadu", 24, "Harbour Town", "Attacker", 15, 1310, 9, 5, 21, 22, "7.30"),
    ("Ekow Mensah", 22, "Lakeside FC", "Midfielder", 15, 1290, 5, 8, 12, 37, "7.35"),
    ("Nana Owusu", 20, "Ridge City", "Midfielder", 12, 870, 4, 6, 9, 28, "7.21"),
    ("Kojo Asare", 26, "Forest Hill", "Attacker", 15, 1350, 8, 1, 19, 8, "6.95"),
    ("Fiifi Quaye", 18, "River Bend", "Attacker", 9, 410, 4, 1, 8, 5, "7.05"),
    ("Kwesi Antwi", 23, "Hilltop Athletic", "Midfielder", 14, 1200, 3, 7, 7, 31, "7.12"),
    ("Paa Kwesi Addo", 25, "Sunset Wanderers", "Attacker", 15, 1260, 6, 2, 14, 11, "6.88"),
    ("Kobby Frimpong", 21, "Harbour Town", "Midfielder", 13, 980, 3, 4, 6, 19, "6.97"),
    ("Selorm Agbeko", 20, "Lakeside FC", "Attacker", 11, 720, 5, 2, 11, 7, "7.02"),
    ("Nii Lartey", 27, "Savannah Rovers", "Defender", 15, 1350, 2, 1, 4, 6, "6.91"),
]

_CLUBS = [  # club, played, won, drawn, lost, goal difference, points, form
    ("Ridge City", 15, 10, 3, 2, 17, 33, "WWDWW"),
    ("Harbour Town", 15, 9, 4, 2, 12, 31, "WDWWL"),
    ("Lakeside FC", 15, 8, 4, 3, 9, 28, "DWWLW"),
    ("Savannah Rovers", 15, 7, 4, 4, 4, 25, "LWDWW"),
    ("Forest Hill", 15, 6, 3, 6, 0, 21, "WLLDW"),
    ("Hilltop Athletic", 15, 4, 5, 6, -5, 17, "DLDWL"),
    ("Sunset Wanderers", 15, 3, 4, 8, -14, 13, "LLDLW"),
    ("River Bend", 15, 2, 3, 10, -23, 9, "LLLDL"),
]

_FIXTURES = [
    ("2026-12-06T15:00:00+00:00", "Ridge City", "Harbour Town", "Ridge Park"),
    ("2026-12-06T18:00:00+00:00", "Lakeside FC", "Savannah Rovers", "Lakeside Arena"),
    ("2026-12-07T15:00:00+00:00", "Forest Hill", "River Bend", "Forest Ground"),
    ("2026-12-07T18:00:00+00:00", "Hilltop Athletic", "Sunset Wanderers", "Hilltop Park"),
]


def _player(row):
    name, age, club, pos, apps, mins, goals, assists, on, key, rating = row
    return {"player": {"name": name, "age": age, "nationality": "Demo"},
            "statistics": [{"team": {"name": club},
                            "games": {"appearences": apps, "minutes": mins, "position": pos, "rating": rating},
                            "goals": {"total": goals, "assists": assists},
                            "shots": {"on": on}, "passes": {"key": key}}]}


def _wrong_league(params: dict) -> bool:
    """Like the real service, return nothing for a league or season that does not exist here."""
    league = params.get("league")
    season = params.get("season")
    return (league is not None and int(league) != LEAGUE_ID) or (season is not None and int(season) != SEASON)


def respond(path: str, params: dict) -> list:
    if path != "leagues" and _wrong_league(params):
        return []
    if path == "leagues":
        return [LEAGUE]  # in demo mode every search finds the demo league
    if path == "players/topscorers":
        return [_player(r) for r in sorted(_PLAYERS, key=lambda r: -r[6])]
    if path == "players":
        wanted = str(params.get("search", "")).lower()
        return [_player(r) for r in _PLAYERS if wanted in r[0].lower()]
    if path == "standings":
        rows = [{"rank": i + 1, "team": {"name": c}, "points": pts, "goalsDiff": gd, "group": "Demo League",
                 "form": form, "all": {"played": p, "win": w, "draw": d, "lose": l}}
                for i, (c, p, w, d, l, gd, pts, form) in enumerate(_CLUBS)]
        return [{"league": {"standings": [rows]}}]
    if path == "fixtures":
        n = int(params.get("next", 10))
        return [{"fixture": {"date": d, "venue": {"name": v}}, "league": {"round": "Matchday 16"},
                 "teams": {"home": {"name": h}, "away": {"name": a}}} for d, h, a, v in _FIXTURES[:n]]
    return []
