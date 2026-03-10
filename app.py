import streamlit as st
import pandas as pd
import requests
import json
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Arc, FancyArrowPatch

st.set_page_config(page_title="Statsbomb Open Data Explorer", layout="wide")

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"

# ── helpers ───────────────────────────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def fetch_json(url):
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    return r.json()

@st.cache_data(show_spinner=False)
def load_competitions():
    return pd.DataFrame(fetch_json(f"{BASE}/competitions.json"))

@st.cache_data(show_spinner=False)
def load_matches(competition_id, season_id):
    return pd.DataFrame(fetch_json(f"{BASE}/matches/{competition_id}/{season_id}.json"))

@st.cache_data(show_spinner=False)
def load_events(match_id):
    return fetch_json(f"{BASE}/events/{match_id}.json")

def flatten_events(raw):
    rows = []
    for e in raw:
        row = {
            "index":       e.get("index"),
            "period":      e.get("period"),
            "minute":      e.get("minute"),
            "second":      e.get("second"),
            "type":        e.get("type", {}).get("name"),
            "team":        e.get("team", {}).get("name"),
            "player":      e.get("player", {}).get("name"),
            "position":    e.get("position", {}).get("name"),
            "play_pattern": e.get("play_pattern", {}).get("name"),
        }
        # location
        loc = e.get("location")
        if loc:
            row["x"], row["y"] = loc[0], loc[1]

        # type-specific sub-dicts
        for key in ["pass", "shot", "carry", "dribble", "pressure",
                    "ball_receipt", "interception", "duel", "clearance", "block"]:
            sub = e.get(key, {})
            if sub:
                for k, v in sub.items():
                    col = f"{key}_{k}"
                    if isinstance(v, dict):
                        row[col] = v.get("name")
                    elif isinstance(v, list):
                        row[col] = str(v)
                    else:
                        row[col] = v
        rows.append(row)
    return pd.DataFrame(rows)

def shot_table(df):
    cols = [c for c in df.columns if c.startswith("shot_") or c in
            ["minute", "second", "period", "player", "team", "x", "y"]]
    shots = df[df["type"] == "Shot"][cols].copy()
    rename = {
        "shot_statsbomb_xg": "xG",
        "shot_outcome": "outcome",
        "shot_technique": "technique",
        "shot_body_part": "body_part",
        "shot_type": "situation",
        "shot_end_location": "end_location",
    }
    # only rename cols that actually exist
    rename = {k: v for k, v in rename.items() if k in shots.columns}
    shots = shots.rename(columns=rename)
    if "xG" in shots.columns:
        shots["xG"] = shots["xG"].apply(lambda x: round(x, 3) if pd.notna(x) else x)
    return shots.reset_index(drop=True)

def pass_table(df):
    cols = [c for c in df.columns if c.startswith("pass_") or c in
            ["minute", "second", "period", "player", "team", "x", "y"]]
    passes = df[df["type"] == "Pass"][cols].copy()
    rename = {
        "pass_length": "length_m",
        "pass_recipient_name": "recipient",
        "pass_height_name": "height",
        "pass_body_part_name": "body_part",
        "pass_outcome_name": "outcome",
        "pass_end_location": "end_location",
        "pass_technique_name": "technique",
    }
    rename = {k: v for k, v in rename.items() if k in passes.columns}
    passes = passes.rename(columns=rename)
    if "length_m" in passes.columns:
        passes["length_m"] = passes["length_m"].apply(lambda x: round(x, 1) if pd.notna(x) else x)
    return passes.reset_index(drop=True)

def draw_pitch(ax, color="white", line_color="#333333"):
    """Draw a full Statsbomb pitch (120x80) on the given axes."""
    ax.set_facecolor(color)
    lc = line_color
    lw = 1.5

    # Outer boundary
    ax.add_patch(plt.Rectangle((0, 0), 120, 80, fill=False, edgecolor=lc, linewidth=lw))
    # Halfway line
    ax.plot([60, 60], [0, 80], color=lc, linewidth=lw)
    # Centre circle
    centre = plt.Circle((60, 40), 10, fill=False, edgecolor=lc, linewidth=lw)
    ax.add_patch(centre)
    ax.plot(60, 40, "o", color=lc, markersize=2)

    # Penalty areas
    ax.add_patch(plt.Rectangle((0, 18), 18, 44, fill=False, edgecolor=lc, linewidth=lw))
    ax.add_patch(plt.Rectangle((102, 18), 18, 44, fill=False, edgecolor=lc, linewidth=lw))
    # 6-yard boxes
    ax.add_patch(plt.Rectangle((0, 30), 6, 20, fill=False, edgecolor=lc, linewidth=lw))
    ax.add_patch(plt.Rectangle((114, 30), 6, 20, fill=False, edgecolor=lc, linewidth=lw))
    # Goals
    ax.add_patch(plt.Rectangle((-2, 36), 2, 8, fill=False, edgecolor=lc, linewidth=lw, linestyle="--"))
    ax.add_patch(plt.Rectangle((120, 36), 2, 8, fill=False, edgecolor=lc, linewidth=lw, linestyle="--"))
    # Penalty spots
    ax.plot(12, 40, "o", color=lc, markersize=3)
    ax.plot(108, 40, "o", color=lc, markersize=3)
    # Penalty arcs
    left_arc = Arc((12, 40), 20, 20, angle=0, theta1=307, theta2=233, color=lc, linewidth=lw)
    right_arc = Arc((108, 40), 20, 20, angle=0, theta1=127, theta2=53, color=lc, linewidth=lw)
    ax.add_patch(left_arc)
    ax.add_patch(right_arc)

    ax.set_xlim(-3, 123)
    ax.set_ylim(-3, 83)
    ax.set_aspect("equal")
    ax.axis("off")


def shot_map_fig(shots_df, team_home, team_away, pitch_color="white"):
    """Return a matplotlib figure with shot map for both teams."""
    # Outcome grouping
    def outcome_group(o):
        if o == "Goal":
            return "Goal"
        elif o in ("Saved", "Saved Off T", "Saved To Post"):
            return "Saved"
        elif o in ("Missed", "Off T", "Post", "Wayward"):
            return "Off Target"
        else:
            return "Blocked"

    shots_df = shots_df.copy()
    shots_df["outcome_group"] = shots_df["outcome"].apply(outcome_group) if "outcome" in shots_df.columns else "Unknown"

    # Flip away team shots so both attack right (x=120)
    # Home team: attacks right half (x > 60 typically)
    # We mirror each team's shots so all attack left-to-right toward x=120
    def normalize_x(row, team):
        if team == team_away:
            return 120 - row["x"], 80 - row["y"]
        return row["x"], row["y"]

    dark = pitch_color != "white"
    fig_bg    = "#1a1a1a" if dark else "#f8f8f8"
    line_col  = "#cccccc" if dark else "#555555"
    text_col  = "#ffffff" if dark else "#333333"

    fig, axes = plt.subplots(1, 2, figsize=(16, 6), facecolor=fig_bg)

    COLORS = {
        "Goal":       {"color": "#2ecc71", "edgecolor": "#ffffff", "marker": "o", "zorder": 5},
        "Saved":      {"color": "#e74c3c", "edgecolor": "#ffffff", "marker": "o", "zorder": 4},
        "Off Target": {"color": "#f39c12", "edgecolor": "#ffffff", "marker": "^", "zorder": 3},
        "Blocked":    {"color": "#bdc3c7", "edgecolor": "#ffffff", "marker": "s", "zorder": 2},
    }

    for ax, team in zip(axes, [team_home, team_away]):
        draw_pitch(ax, color=pitch_color, line_color=line_col)
        ax.set_facecolor(pitch_color)
        team_shots = shots_df[shots_df["team"] == team].copy()

        # Normalize direction — both teams attack toward x=120
        if team == team_away:
            team_shots["x"] = 120 - team_shots["x"]
            team_shots["y"] = 80 - team_shots["y"]

        total_xg = team_shots["xG"].sum() if "xG" in team_shots.columns else 0
        goals = (team_shots["outcome_group"] == "Goal").sum()

        for group, style in COLORS.items():
            subset = team_shots[team_shots["outcome_group"] == group]
            if subset.empty:
                continue
            sizes = (subset["xG"].fillna(0.05) * 800 + 40) if "xG" in subset.columns else 80
            ax.scatter(
                subset["x"], subset["y"],
                s=sizes,
                c=style["color"],
                edgecolors=style["edgecolor"],
                marker=style["marker"],
                linewidths=0.8,
                alpha=0.9,
                zorder=style["zorder"],
            )

        ax.set_title(f"{team}", fontsize=13, fontweight="bold", pad=8, color=text_col)
        ax.text(60, -1.5, f"Goals: {goals}   |   xG: {total_xg:.2f}", ha="center", va="top",
                fontsize=10, color=text_col)

    # Shared legend
    legend_elements = []
    for group, style in COLORS.items():
        legend_elements.append(
            plt.scatter([], [], s=80, c=style["color"], edgecolors=style["edgecolor"],
                        marker=style["marker"], linewidths=0.8, label=group, alpha=0.85)
        )
    legend_elements.append(
        plt.scatter([], [], s=40,  c="#aaaaaa", edgecolors="#888888", marker="o",
                    linewidths=0.8, label="small dot = low xG", alpha=0.6)
    )
    legend_elements.append(
        plt.scatter([], [], s=300, c="#aaaaaa", edgecolors="#888888", marker="o",
                    linewidths=0.8, label="large dot = high xG", alpha=0.6)
    )

    fig.legend(
        handles=legend_elements,
        loc="lower center",
        ncol=len(legend_elements),
        fontsize=9,
        frameon=True,
        framealpha=0.9,
        bbox_to_anchor=(0.5, -0.04),
    )
    fig.tight_layout(rect=[0, 0.05, 1, 1])
    return fig


def pressure_table(df):
    cols = [c for c in df.columns if c.startswith("pressure_") or c in
            ["minute", "second", "period", "player", "team", "x", "y"]]
    return df[df["type"] == "Pressure"][cols].reset_index(drop=True)

# ── UI ────────────────────────────────────────────────────────────────────────

st.title("Statsbomb Open Data Explorer")
st.caption("Source: github.com/statsbomb/open-data")

with st.spinner("Loading competitions..."):
    comp_df = load_competitions()

# ── sidebar selectors ─────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Select Match")

    comp_names = sorted(comp_df["competition_name"].unique())
    comp_name = st.selectbox("Competition", comp_names)

    filtered = comp_df[comp_df["competition_name"] == comp_name]
    season_options = {
        row["season_name"]: (row["competition_id"], row["season_id"])
        for _, row in filtered.iterrows()
    }
    season_name = st.selectbox("Season", sorted(season_options.keys(), reverse=True))
    comp_id, season_id = season_options[season_name]

    with st.spinner("Loading matches..."):
        match_df = load_matches(comp_id, season_id)

    def match_label(row):
        return f"{row['match_date']}  {row['home_team']['home_team_name']} {row['home_score']}–{row['away_score']} {row['away_team']['away_team_name']}"

    match_labels = {match_label(row): row["match_id"] for _, row in match_df.iterrows()}
    selected_label = st.selectbox("Match", list(match_labels.keys()))
    match_id = match_labels[selected_label]

# ── load & flatten events ─────────────────────────────────────────────────────
with st.spinner("Loading events..."):
    raw = load_events(match_id)
    df = flatten_events(raw)

# ── tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab_map, tab4, tab5 = st.tabs(
    ["Event Summary", "All Events", "Shots & xG", "Shot Map", "Passes", "Pressure"]
)

# TAB 1 — summary
with tab1:
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Events", len(df))
    col2.metric("Total Shots", len(df[df["type"] == "Shot"]))
    col3.metric("Total Passes", len(df[df["type"] == "Pass"]))

    st.subheader("Events by Type")
    summary = (
        df.groupby(["type", "team"])
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
    )
    st.dataframe(summary, use_container_width=True, height=400)

    st.subheader("xG Summary")
    shots = shot_table(df)
    if "xG" in shots.columns and "team" in shots.columns:
        xg_sum = shots.groupby("team")["xG"].agg(["sum", "count"]).rename(
            columns={"sum": "Total xG", "count": "Shots"}
        ).round(3)
        xg_sum["xG per Shot"] = (xg_sum["Total xG"] / xg_sum["Shots"]).round(3)
        st.dataframe(xg_sum, use_container_width=True)

# TAB 2 — all events filterable
with tab2:
    st.subheader("All Events")
    event_types = ["All"] + sorted(df["type"].dropna().unique().tolist())
    selected_type = st.selectbox("Filter by event type", event_types, key="all_filter")
    teams = ["All"] + sorted(df["team"].dropna().unique().tolist())
    selected_team = st.selectbox("Filter by team", teams, key="team_filter")

    view = df.copy()
    if selected_type != "All":
        view = view[view["type"] == selected_type]
    if selected_team != "All":
        view = view[view["team"] == selected_team]

    display_cols = ["index", "period", "minute", "second", "type", "team", "player", "position", "play_pattern", "x", "y"]
    display_cols = [c for c in display_cols if c in view.columns]
    st.dataframe(view[display_cols], use_container_width=True, height=500)
    st.caption(f"{len(view)} events shown")

# TAB 3 — shots
with tab3:
    st.subheader("Shots & xG")
    shots = shot_table(df)
    if shots.empty:
        st.info("No shots in this match.")
    else:
        # summary bar
        goals = shots[shots.get("outcome", shots.get("shot_outcome", pd.Series(dtype=str))) == "Goal"] if "outcome" in shots.columns else pd.DataFrame()
        c1, c2, c3 = st.columns(3)
        c1.metric("Total Shots", len(shots))
        c2.metric("Goals", len(shots[shots["outcome"] == "Goal"]) if "outcome" in shots.columns else "-")
        c3.metric("Total xG", round(shots["xG"].sum(), 3) if "xG" in shots.columns else "-")

        st.dataframe(shots, use_container_width=True, height=450)

        if "xG" in shots.columns and "player" in shots.columns:
            st.subheader("xG by Player")
            xg_player = shots.groupby(["player", "team"])["xG"].agg(["sum", "count"]).rename(
                columns={"sum": "Total xG", "count": "Shots"}
            ).sort_values("Total xG", ascending=False).round(3)
            xg_player["xG per Shot"] = (xg_player["Total xG"] / xg_player["Shots"]).round(3)
            st.dataframe(xg_player, use_container_width=True)

# TAB — Shot Map
with tab_map:
    st.subheader("Shot Map")
    shots_m = shot_table(df)
    if shots_m.empty or "x" not in shots_m.columns:
        st.info("No shot data available for this match.")
    else:
        teams_in_match = sorted(shots_m["team"].dropna().unique().tolist())
        if len(teams_in_match) >= 2:
            team_home_m, team_away_m = teams_in_match[0], teams_in_match[1]
        elif len(teams_in_match) == 1:
            team_home_m, team_away_m = teams_in_match[0], teams_in_match[0]
        else:
            st.info("No team data available.")
            st.stop()

        pitch_bg = st.radio("Pitch color", ["white", "#2d6a2d"], horizontal=True,
                            format_func=lambda x: "Light" if x == "white" else "Dark green")

        fig = shot_map_fig(shots_m, team_home_m, team_away_m, pitch_color=pitch_bg)
        st.pyplot(fig, use_container_width=True)
        plt.close(fig)

        st.caption(
            "Dot size = xG value (larger = higher chance). "
            "All shots shown attacking left-to-right. "
            "Coordinates from Statsbomb open data (pitch: 120×80 units)."
        )

# TAB 4 — passes
with tab4:
    st.subheader("Passes")
    passes = pass_table(df)
    if passes.empty:
        st.info("No passes in this match.")
    else:
        c1, c2 = st.columns(2)
        c1.metric("Total Passes", len(passes))
        if "length_m" in passes.columns:
            c2.metric("Avg Pass Length (m)", round(passes["length_m"].mean(), 1))

        # filter by team
        teams_p = ["All"] + sorted(passes["team"].dropna().unique().tolist())
        sel_team = st.selectbox("Filter by team", teams_p, key="pass_team")
        view_p = passes if sel_team == "All" else passes[passes["team"] == sel_team]
        st.dataframe(view_p, use_container_width=True, height=450)

        if "length_m" in passes.columns and "player" in passes.columns:
            st.subheader("Pass Volume & Avg Length by Player")
            pp = passes.groupby(["player", "team"])["length_m"].agg(["count", "mean"]).rename(
                columns={"count": "Passes", "mean": "Avg Length (m)"}
            ).sort_values("Passes", ascending=False).round(1)
            st.dataframe(pp, use_container_width=True)

# TAB 5 — pressure
with tab5:
    st.subheader("Pressure Events")
    pressure = pressure_table(df)
    if pressure.empty:
        st.info("No pressure events recorded.")
    else:
        c1, c2 = st.columns(2)
        c1.metric("Total Pressure Events", len(pressure))
        if "team" in pressure.columns:
            by_team = pressure["team"].value_counts()
            c2.metric("Most Pressing Team", f"{by_team.index[0]} ({by_team.iloc[0]})")

        st.dataframe(pressure, use_container_width=True, height=400)

        if "team" in pressure.columns:
            st.subheader("Pressure by Player")
            pp = pressure.groupby(["player", "team"]).size().reset_index(name="Pressures")
            pp = pp.sort_values("Pressures", ascending=False)
            st.dataframe(pp, use_container_width=True)
