# Statsbomb Open Data Explorer

An interactive football analytics app built with Streamlit, powered by [Statsbomb open data](https://github.com/statsbomb/open-data).

**Live app:** [statsbomb-explorer.streamlit.app](https://statsbomb-explorer-nmjlw8fmvqvr5aohdvzjgb.streamlit.app/)

---

## What it does

Explore detailed match event data from Statsbomb's free open dataset — covering competitions including the Champions League, Women's World Cup, La Liga, and more.

### Features

| Tab | Description |
|-----|-------------|
| **Event Summary** | Match overview — total events, shots, passes, xG summary per team |
| **All Events** | Filterable table of all ~3,500 events per match by type and team |
| **Shots & xG** | Shot log with xG values, outcomes, and xG breakdown by player |
| **Shot Map** | Visual pitch map — dot size = xG, color = outcome, both teams attacking same direction |
| **Passes** | Pass log with length, recipient, height, outcome — filterable by team |
| **Pressure** | Pressing events per team and player |

### Shot Map
- Goals: green circle
- Saved: red circle
- Off Target: orange triangle
- Blocked: grey square
- Dot size proportional to xG value
- Light / Dark green pitch toggle

---

## Tech Stack

- **Python** — data processing with Pandas
- **Streamlit** — interactive web app
- **Matplotlib** — pitch and shot map rendering
- **Statsbomb Open Data** — fetched live via GitHub raw API (no API key required)

---

## How to run locally

```bash
git clone https://github.com/TwinAnalytics/statsbomb-explorer.git
cd statsbomb-explorer
pip install -r requirements.txt
streamlit run app.py
```

---

## Data source

All data is from [Statsbomb Open Data](https://github.com/statsbomb/open-data) — free to use for personal and educational projects under the Statsbomb Open Data licence.

---

## Author

Stefan Hofmann · [github.com/TwinAnalytics](https://github.com/TwinAnalytics)
