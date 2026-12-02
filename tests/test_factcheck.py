from scout.factcheck import check, highlight, numbers_in

STEPS = [{"tool": "top_scorers", "args": {}, "result": [
    {"name": "Kofi Ansah", "goals": 11, "goals_per90": 0.84, "average_rating": 7.42}]}]


def test_numbers_are_collected_from_nested_results_and_text():
    assert numbers_in({"a": [1, {"b": "rated 7.42"}], "flag": True}) == {1.0, 7.42}


def test_traced_and_invented_numbers():
    result = check("Kofi Ansah has 11 goals, 0.84 per 90, and 5 assists.", STEPS)
    statuses = {c["text"]: c["status"] for c in result["claims"]}
    assert statuses == {"11": "found", "0.84": "found", "90": "constant", "5": "not_found"}
    assert (result["found"], result["not_found"]) == (2, 1)


def test_list_markers_and_numbers_from_the_question_are_not_claims():
    result = check("1. Kofi Ansah: 11 goals\n2. Next player", STEPS, question="Top 3 scorers?")
    assert [c["text"] for c in result["claims"]] == ["11"]
    assert check("Here are the top 3.", STEPS, question="Top 3 scorers?")["claims"][0]["status"] == "from_question"


def test_highlight_escapes_html_and_marks_numbers():
    result = check("<b>11</b> goals", STEPS)
    out = highlight("<b>11</b> goals", result)
    assert "&lt;b&gt;" in out and '<mark class="found"' in out


FIXTURES = [{"tool": "upcoming_fixtures", "args": {}, "result": [
    {"date_utc": "2026-12-06T15:00:00+00:00", "home": "Ridge City", "away": "Harbour Town"}]}]


def test_a_date_and_time_is_one_claim_not_eight_numbers():
    result = check("Ridge City play on 2026-12-06T15:00:00+00:00.", FIXTURES)
    assert [c["text"] for c in result["claims"]] == ["2026-12-06T15:00:00+00:00"]
    assert result["found"] == 1


def test_short_dates_and_times_are_traced_or_flagged():
    assert check("Kick-off is 2026-12-06 at 15:00.", FIXTURES)["found"] == 2
    assert check("Kick-off is 2026-12-09 at 19:30.", FIXTURES)["not_found"] == 2


def test_markdown_survives_highlighting():
    result = check("**Kofi Ansah**\n- 11 goals", STEPS)
    out = highlight("**Kofi Ansah**\n- 11 goals", result)
    assert "**Kofi Ansah**\n- " in out
