"""Run the agent loop with a scripted model instead of a real one, on the demo league."""
from scout import agent, api


class ScriptedModel:
    """Replays a fixed list of replies, and records what it was sent."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []

    def __call__(self, messages, tools):
        self.seen.append(messages)
        return self.replies.pop(0)


def call(name, **args):
    return {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": name, "arguments": args}}]}


def test_agent_calls_tools_then_answers_and_is_fact_checked(monkeypatch):
    monkeypatch.setattr(api, "MODE", "demo")
    model = ScriptedModel([
        call("find_leagues", country="Demo"),
        call("top_scorers", league_id="9001", season=2026, limit=3),  # id sent as text, as small models do
        {"role": "assistant", "content": "Kofi Ansah leads with 11 goals and 0.84 per 90. He also has 99 assists."},
    ])
    result = agent.run_agent("Who scores most?", model)
    assert [s["tool"] for s in result["steps"]] == ["find_leagues", "top_scorers"]
    assert result["steps"][1]["result"][0]["name"] == "Kofi Ansah"
    assert result["check"]["found"] == 2 and result["check"]["not_found"] == 1  # the invented 99
    assert model.seen[-1][-1]["role"] == "tool"  # tool results were passed back to the model


def test_unknown_tools_and_bad_arguments_come_back_as_errors():
    assert "error" in agent.run_tool("no_such_tool", {})
    assert "error" in agent.run_tool("player_profile", {"name": "Ab", "league_id": 1, "season": 2026})


def test_tool_specs_reuse_the_mcp_schemas():
    specs = {s["function"]["name"]: s["function"] for s in agent.tool_specs()}
    assert set(specs) == set(agent.TOOLS)
    assert specs["top_scorers"]["parameters"]["properties"]["league_id"]["type"] == "integer"


def test_app_context_reaches_the_model(monkeypatch):
    monkeypatch.setattr(api, "MODE", "demo")
    model = ScriptedModel([{"role": "assistant", "content": "Done."}])
    agent.run_agent("Who leads?", model, context="The scout is viewing league_id=9001, current_season=2026.")
    assert "league_id=9001" in model.seen[0][0]["content"]
