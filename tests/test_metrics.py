from scout.metrics import compare, per90, summarise_player

# A record shaped like API-Football's, split across two competitions,
# with the gaps the real service has (None values, rating as text).
SAMPLE = {
    "player": {"name": "Sample Player", "age": 22, "nationality": "Ghana"},
    "statistics": [
        {
            "team": {"name": "Club A"},
            "games": {"appearences": 10, "minutes": 900, "position": "Attacker", "rating": "7.0"},
            "goals": {"total": 6, "assists": 3},
            "shots": {"total": 20, "on": 11},
            "passes": {"key": 9},
        },
        {
            "team": {"name": "Club A"},
            "games": {"appearences": 3, "minutes": 180, "position": "Attacker", "rating": None},
            "goals": {"total": 1, "assists": None},
            "shots": {"total": None, "on": None},
            "passes": {"key": None},
        },
    ],
}


def test_per90_scales_to_ninety_minutes():
    assert per90(6, 900) == 0.6
    assert per90(1, 45) == 2.0


def test_per90_handles_no_minutes():
    assert per90(3, 0) == 0.0


def test_summary_adds_competitions_and_skips_missing_values():
    s = summarise_player(SAMPLE)
    assert s["appearances"] == 13
    assert s["minutes"] == 1080
    assert s["goals"] == 7
    assert s["assists"] == 3
    assert s["goals_per90"] == round(7 * 90 / 1080, 2)
    assert s["shots_on_target"] == 11
    assert s["teams"] == ["Club A"]


def test_rating_ignores_competitions_without_a_rating():
    assert summarise_player(SAMPLE)["average_rating"] == 7.0


def test_compare_names_the_leader_and_ties():
    a = {"name": "A", "goals_per90": 0.5, "assists_per90": 0.2, "goal_contributions_per90": 0.7,
         "key_passes_per90": 1.0, "average_rating": 7.0}
    b = dict(a, name="B", goals_per90=0.6)
    leaders = compare(a, b)["leader_by_metric"]
    assert leaders["goals_per90"] == "B"
    assert leaders["assists_per90"] == "tie"
