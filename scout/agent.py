"""The agent loop: a local model decides which tools to call, reads the results, and answers.

    question -> model -> tool call? -> run tool -> result back to model -> ... -> final answer

The tool list and descriptions come straight from the MCP server, so the
app and Claude Desktop see exactly the same tools.
"""
import asyncio
import inspect
import json

import requests

from scout import server
from scout.factcheck import check

SYSTEM = (
    "You are Glassbox Scout, a football scouting assistant. "
    "Always use the tools to get data. Never state a number that did not come from a tool result. "
    "Never guess a league_id or season: always call find_leagues first and use the league_id and "
    "current_season it returns. "
    "To rank players by a per-90 rate, call top_scorers with sort_by set to that rate "
    "(for example sort_by=\"goals_per90\") instead of ranking by total goals. "
    "Answer in a few short sentences or a short list, and include the key figures."
)

TOOLS = {name: getattr(server, name) for name in
         ["find_leagues", "league_table", "top_scorers", "player_profile", "compare_players", "upcoming_fixtures"]}

MAX_STEPS = 6


def tool_specs() -> list[dict]:
    """Describe the tools in the format Ollama expects, using the MCP server's own schemas."""
    tools = asyncio.run(server.server.list_tools())
    return [{"type": "function",
             "function": {"name": t.name, "description": t.description, "parameters": t.input_schema}}
            for t in tools]


def _coerce(fn, args: dict) -> dict:
    """Small models sometimes send "9001" instead of 9001. Convert to the types the function declares."""
    out = {}
    params = inspect.signature(fn).parameters
    for key, value in (args or {}).items():
        if key not in params:
            continue
        kind = params[key].annotation
        try:
            out[key] = kind(value) if kind in (int, float, str) else value
        except (TypeError, ValueError):
            out[key] = value
    return out


def run_tool(name: str, args: dict):
    if name not in TOOLS:
        return {"error": f"There is no tool called {name}."}
    try:
        return TOOLS[name](**_coerce(TOOLS[name], args))
    except Exception as err:  # the model reads the error and can try again
        return {"error": str(err)}


class OllamaChat:
    """Send the conversation and the tool list to a local model through Ollama."""

    def __init__(self, model: str = "qwen2.5:7b", host: str = "http://localhost:11434"):
        self.model, self.host = model, host

    def __call__(self, messages: list[dict], tools: list[dict]) -> dict:
        reply = requests.post(f"{self.host}/api/chat", timeout=300, json={
            "model": self.model, "messages": messages, "tools": tools,
            "stream": False, "options": {"temperature": 0}})
        if reply.status_code == 404:
            raise RuntimeError(f"Ollama does not have '{self.model}'. Run: ollama pull {self.model}")
        reply.raise_for_status()
        return reply.json()["message"]


def run_agent(question: str, chat, history: list[dict] | None = None, context: str = "") -> dict:
    """Answer one question. Returns the answer, every tool step taken, and the fact check.

    context tells the model what the scout is looking at in the app (the selected league
    and season), so it does not have to guess ids that small models often get wrong.
    """
    tools = tool_specs()
    system = SYSTEM + ("\n\n" + context if context else "")
    messages = [{"role": "system", "content": system}, *(history or []), {"role": "user", "content": question}]
    steps = []
    for _ in range(MAX_STEPS):
        message = chat(messages, tools)
        calls = message.get("tool_calls") or []
        if not calls:
            answer = (message.get("content") or "").strip()
            return {"answer": answer, "steps": steps, "check": check(answer, steps, question)}
        messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": calls})
        for call in calls:
            name = call["function"]["name"]
            args = call["function"].get("arguments") or {}
            if isinstance(args, str):
                args = json.loads(args or "{}")
            result = run_tool(name, args)
            steps.append({"tool": name, "args": args, "result": result})
            messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result)})
    answer = "I could not finish within the step limit. The evidence gathered so far is shown below."
    return {"answer": answer, "steps": steps, "check": check(answer, steps, question)}
