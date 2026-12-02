"""Glassbox Scout: a football scouting assistant that shows its working.

Run with:  streamlit run app.py
"""
import json
import os

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from scout import agent, api, server
from scout.demo_data import LEAGUE_ID, SEASON
from scout.factcheck import highlight

st.set_page_config(page_title="Glassbox Scout", layout="wide")
st.markdown("""
<style>
mark.found {background:#d4f0e0; color:#0a5c34; padding:0 3px; border-radius:3px; font-weight:600}
mark.not_found {background:#fde2bd; color:#8a4300; padding:0 3px; border-radius:3px; font-weight:600;
                text-decoration: underline wavy #c26a00}
.answer {font-size:1.02rem; line-height:1.65}
.pill {display:inline-block; font-size:.82rem; padding:2px 10px; border-radius:99px; margin:6px 6px 0 0}
.pill.ok {background:#d4f0e0; color:#0a5c34} .pill.warn {background:#fde2bd; color:#8a4300}
</style>""", unsafe_allow_html=True)

METRICS = {"goals_per90": "Goals per 90", "assists_per90": "Assists per 90",
           "shots_on_target_per90": "Shots on target per 90", "key_passes_per90": "Key passes per 90",
           "average_rating": "Average rating"}


# ---------- data helpers (cached, keyed by data source so demo and live never mix) ----------
@st.cache_data(ttl=600, show_spinner=False)
def leagues_for(mode: str, country: str):
    return server.find_leagues(country=country)


@st.cache_data(ttl=600, show_spinner=False)
def scorers(mode: str, league_id: int, season: int):
    return server.top_scorers(league_id, season, limit=20)


@st.cache_data(ttl=600, show_spinner=False)
def table(mode: str, league_id: int, season: int):
    return server.league_table(league_id, season)


@st.cache_data(ttl=600, show_spinner=False)
def fixtures(mode: str, league_id: int):
    return server.upcoming_fixtures(league_id, 8)


def ollama_models() -> list[str] | None:
    try:
        return [m["name"] for m in requests.get("http://localhost:11434/api/tags", timeout=2).json()["models"]]
    except Exception:
        return None


# ---------- sidebar: settings ----------
with st.sidebar:
    st.header("Settings")
    source = st.radio("Football data", ["Demo league (fictional)", "Live: API-Football"])
    mode = "demo" if source.startswith("Demo") else "live"
    api.set_mode(mode)
    if mode == "live":
        key = st.text_input("API-Football key", type="password", value=os.environ.get("API_FOOTBALL_KEY", ""))
        if key:
            os.environ["API_FOOTBALL_KEY"] = key

    st.subheader("League")
    league_id, season, league_name = LEAGUE_ID, SEASON, "Pitchside Demo League"
    if mode == "demo":
        st.caption("Pitchside Demo League, season 2026. All clubs, players and numbers are invented.")
    else:
        country = st.text_input("Country", "Ghana")
        try:
            options = leagues_for(mode, country)
            if options:
                choice = st.selectbox("League", options, format_func=lambda l: f"{l['name']} ({l['current_season']})")
                league_id, season, league_name = choice["league_id"], choice["current_season"], choice["name"]
            else:
                st.warning("No leagues found for that country.")
        except Exception as err:
            st.error(str(err))

    st.subheader("AI model")
    model = st.text_input("Local model (Ollama)", "qwen2.5:7b")
    installed = ollama_models()
    if installed is None:
        st.error("Ollama is not running. Open the Ollama app.")
    elif model not in installed and f"{model}:latest" not in installed:
        st.warning(f"'{model}' is not installed. In a terminal: ollama pull {model}")
    else:
        st.success(f"{model} is ready")

# ---------- header ----------
st.title("Glassbox Scout")
st.caption("A football scouting assistant that shows its working. Every number in an answer is checked "
           "against the data the AI actually fetched: green means traced to the data, amber means the AI wrote "
           "a number no tool returned.")

ask_tab, compare_tab, table_tab = st.tabs(["Ask the scout", "Compare players", "League table"])

# ---------- tab 1: ask the scout ----------
with ask_tab:
    st.session_state.setdefault("turns", [])
    examples = ["Who are the three most productive attackers per 90 minutes?",
                "Compare Kofi Ansah and Kwame Boadu.",
                "Which teams are in the top four, and who do they play next?"]
    if mode == "live":
        examples = ["Who is top of the league, and what is their recent form?",
                    "Who are the top five scorers, ranked by goals per 90?",
                    "Which fixtures are coming up next?"]
    picked = None
    for col, text in zip(st.columns(len(examples)), examples):
        if col.button(text, width="stretch"):
            picked = text

    for turn in st.session_state.turns:
        with st.chat_message("user"):
            st.write(turn["question"])
        with st.chat_message("assistant"):
            result = turn["result"]
            st.markdown(highlight(result["answer"], result["check"]), unsafe_allow_html=True)
            found, missing = result["check"]["found"], result["check"]["not_found"]
            pills = f'<span class="pill ok">{found} numbers traced to the data</span>'
            if missing:
                pills += f'<span class="pill warn">{missing} not found in any tool result</span>'
            st.markdown(pills, unsafe_allow_html=True)
            with st.expander(f"Evidence trail: {len(result['steps'])} tool calls"):
                if not result["steps"]:
                    st.info("The model answered without calling any tool, so none of its numbers can be traced.")
                for i, step in enumerate(result["steps"], 1):
                    st.markdown(f"**{i}. `{step['tool']}`** with `{json.dumps(step['args'])}`")
                    data = step["result"]
                    if isinstance(data, dict) and "player_a" in data:
                        st.dataframe(pd.DataFrame([data["player_a"], data["player_b"]]), hide_index=True)
                    elif isinstance(data, list) and data and isinstance(data[0], dict):
                        st.dataframe(pd.DataFrame(data), hide_index=True)
                    else:
                        st.json(data)

    question = st.chat_input("Ask about players, tables or fixtures") or picked
    if question:
        history = []
        for turn in st.session_state.turns[-3:]:
            history += [{"role": "user", "content": turn["question"]},
                        {"role": "assistant", "content": turn["result"]["answer"]}]
        with st.spinner("The scout is gathering data..."):
            try:
                context = (f"The scout is viewing {league_name}: league_id={league_id}, current_season={season}. "
                           "Use these for questions about the league unless the user names a different league.")
                result = agent.run_agent(question, agent.OllamaChat(model), history, context)
                st.session_state.turns.append({"question": question, "result": result})
                st.rerun()
            except requests.ConnectionError:
                st.error("Cannot reach Ollama. Open the Ollama app and try again.")
            except Exception as err:
                st.error(str(err))

# ---------- tab 2: compare players ----------
with compare_tab:
    st.write("Pick two players from the league's top scorers. Every figure is per 90 minutes, so "
             "substitutes and starters are compared fairly. No AI model is needed for this tab.")
    try:
        pool = scorers(mode, league_id, season)
    except Exception as err:
        pool = []
        st.error(str(err))
    if len(pool) >= 2:
        names = [p["name"] for p in pool]
        c1, c2 = st.columns(2)
        a = pool[names.index(c1.selectbox("Player A", names, index=0))]
        b = pool[names.index(c2.selectbox("Player B", names, index=1))]
        low = {m: min((p.get(m) or 0) for p in pool) for m in METRICS}
        high = {m: max((p.get(m) or 0) for p in pool) for m in METRICS}

        def scale(player, m):  # 0 = lowest among these players, 1 = highest
            spread = high[m] - low[m]
            return 0.08 + 0.92 * ((player.get(m) or 0) - low[m]) / spread if spread else 0.5
        fig = go.Figure()
        for player, colour in ((a, "#1f6f8b"), (b, "#c0620c")):
            values = [scale(player, m) for m in METRICS]
            fig.add_trace(go.Scatterpolar(
                r=values + values[:1], theta=list(METRICS.values()) + [list(METRICS.values())[0]],
                fill="toself", name=player["name"], line_color=colour, opacity=0.75,
                customdata=[player.get(m) for m in METRICS] + [player.get(list(METRICS)[0])],
                hovertemplate="%{theta}: %{customdata}<extra>%{fullData.name}</extra>"))
        fig.update_layout(polar={"radialaxis": {"range": [0, 1], "showticklabels": False}},
                          height=460, margin={"t": 30, "b": 30}, legend={"orientation": "h"})
        left, right = st.columns([3, 2])
        left.plotly_chart(fig, width="stretch")
        left.caption("Each axis runs from the lowest to the highest value among these top scorers. Hover for the real figures.")
        rows = [{"Measure": label, a["name"]: a.get(m), b["name"]: b.get(m)} for m, label in METRICS.items()]
        rows += [{"Measure": "Minutes", a["name"]: a["minutes"], b["name"]: b["minutes"]},
                 {"Measure": "Age", a["name"]: a["age"], b["name"]: b["age"]}]
        right.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

# ---------- tab 3: league table ----------
with table_tab:
    try:
        rows = table(mode, league_id, season)
        st.dataframe(pd.DataFrame(rows).drop(columns=["group"], errors="ignore"), hide_index=True,
                     width="stretch")
        st.subheader("Next fixtures")
        st.dataframe(pd.DataFrame(fixtures(mode, league_id)), hide_index=True, width="stretch")
    except Exception as err:
        st.error(str(err))
