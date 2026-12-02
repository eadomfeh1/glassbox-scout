# Glassbox Scout

**A football scouting assistant that shows its working.**

Ask a question in plain English. A local language model decides which scouting tools to call, fetches live data, and answers. Then Glassbox Scout **checks every number in the answer against the data the tools returned**:

- **green**: the number is traced to the data
- **amber, underlined**: the model wrote a number that no tool ever returned

Every answer comes with its **evidence trail**: each tool call, its arguments and the exact data it returned. A scout can see where a figure came from before acting on it.

Built for [Pitchside](https://pitchsidegh.com), a football talent platform for Ghana and West Africa.

![Glassbox Scout answering on the demo league, with every number traced to the data and the tool call shown](docs/ask.png)

## Why

Language models write fluent, confident sentences, including numbers that are slightly or entirely wrong. In scouting, a wrong goals-per-90 figure can change who gets a trial. Retrieval and tool use reduce the problem but do not remove it: a model can still misread, round wrongly or invent. Glassbox Scout treats the answer as a set of claims and verifies the numeric ones.

## How it works

```mermaid
flowchart LR
    Q[Scout's question] --> M[Local LLM<br/>via Ollama]
    M -- tool call --> T[Scouting tools<br/>scout/server.py]
    T -- request --> D[(API-Football<br/>or demo league)]
    D --> T
    T -- results --> M
    M -- final answer --> F[Fact check<br/>scout/factcheck.py]
    T -. every result .-> F
    F --> UI[Answer with numbers<br/>marked green or amber,<br/>plus evidence trail]
```

1. **Agent loop** (`scout/agent.py`). The model receives the question and a description of six tools. It replies either with a tool call or with a final answer. Tool results go back to the model, up to six rounds.
2. **Tools** (`scout/server.py`). Find leagues, league table, top scorers, player profile, player comparison, fixtures. Season totals are turned into **per-90-minute** rates in code (`scout/metrics.py`), so the model never does the arithmetic.
3. **Fact check** (`scout/factcheck.py`). Every number in the answer is compared with every number in the tool results. List markers, the unit "per 90" and numbers the user typed are not treated as claims.
4. **One toolset, two front doors.** The same tools are an [MCP](https://modelcontextprotocol.io) server, so Claude Desktop can use them too, and the app builds the local model's tool list from the MCP server's own schemas.

## Try it

Needs Python 3.10+ and [Ollama](https://ollama.com).

```bash
ollama pull qwen2.5:7b          # a free local model that handles tool calls well (about 4.7 GB)

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q                       # 23 tests, no model or key needed
streamlit run app.py
```

The app opens in your browser on the **demo league**: a fictional league with invented clubs and players, so anyone can try it without an API key. Switch to **Live: API-Football** in the sidebar and paste a key from [api-football.com](https://www.api-football.com) for real leagues.

| Tab | What it does | Needs the model? |
|---|---|---|
| Ask the scout | Chat with the agent; fact-checked answers with evidence trail | Yes |
| Compare players | Radar chart and table of two players' per-90 output | No |
| League table | Standings and next fixtures | No |

## Use the tools from Claude Desktop

In Claude Desktop, open **Settings → Developer → Edit Config** and add:

```json
{
  "mcpServers": {
    "glassbox-scout": {
      "command": "/ABSOLUTE/PATH/TO/glassbox-scout/.venv/bin/python",
      "args": ["/ABSOLUTE/PATH/TO/glassbox-scout/run_server.py"],
      "env": { "SCOUT_DATA": "live", "API_FOOTBALL_KEY": "your-key-here" }
    }
  }
}
```

Use `"SCOUT_DATA": "demo"` and no key to try it on the demo league.

## Project layout

| File | Role |
|---|---|
| `app.py` | The Streamlit interface |
| `scout/agent.py` | The agent loop: model, tool calls, results, answer |
| `scout/factcheck.py` | Traces each number in the answer to the tool data |
| `scout/server.py` | The six tools and a scouting-report prompt, served over MCP |
| `scout/metrics.py` | Per-90 rates and player comparison |
| `scout/api.py` | Live API-Football calls, or the demo league |
| `scout/demo_data.py` | The fictional demo league |
| `tests/` | 23 tests: metrics, fact check, agent loop with a scripted model, tools, demo data |

## What testing with a real model taught me

The first runs with `qwen2.5:7b` failed in instructive ways, and each failure changed the design.

| Run | What the model did | What it revealed | Change made |
|---|---|---|---|
| 1 | Guessed a league id, fetched the top 3 scorers **by total goals**, and reported their per-90 figures faithfully | All 12 numbers were traced to the data, yet the ranking was wrong. A fact check on numbers cannot catch the model asking for the wrong data; the evidence trail can | `top_scorers` gained `sort_by` (for example `goals_per90`); the demo league now refuses unknown league ids |
| 2 | Asked for the right ranking but guessed the league again, and gave up when the tool told it to call `find_leagues` | Small models struggle to recover from a tool error by themselves | The app now passes the league and season shown in the sidebar to the model (context engineering) |
| 3 | Used the league from the app and ranked by goals per 90 | Correct answer: Yaw Darko 0.98, Fiifi Quaye 0.88, Kofi Ansah 0.84, every figure traced | |
| 4 | Answered the top-four question correctly, quoting fixture times such as `2026-12-06T15:00:00+00:00` | The fact check split each timestamp into 8 numbers, inflating the count to 32 "traced" numbers. A trust signal that can be inflated is a weak one | Dates and times are now checked as single claims |

Run 1, numbers faithful but ranking wrong:

![Run 1: twelve green numbers but the wrong three players](docs/run1-wrong-ranking.png)

Run 2, the model gave up after a tool error:

![Run 2: the model passed the tool's advice to the user instead of following it](docs/run2-gave-up.png)

## Limits and next steps

- The fact check covers **numbers**, not names or wording. A sentence can still mislabel which player a correct number belongs to. Checking each number against the right entity is the natural next step.
- A number the model computes correctly from tool data (for example a difference between two players) is shown amber, because no tool returned it. That is deliberate: it is a claim worth checking.
- Small local models sometimes skip tools or call them with wrong arguments. The evidence trail makes that visible rather than hiding it.
