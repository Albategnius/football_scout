# ⚽ Football Scout AI Platform

An AI-powered football player scouting platform combining **StatsBomb open data** with **Claude LLM** for intelligent scouting reports and player analysis.

## 🧠 Methodology

This platform implements established football analytics methodologies:

| Paper | Implementation |
|---|---|
| **PlayeRank** (Pappalardo et al., 2019) | Weighted KPI scoring & percentile ranking |
| **McHale & Relton (2018)** | Position-specific KPI framework |
| **Fernandez et al. (2019)** | Cosine similarity player comparison |
| **StatsBomb Event Data** | xG, progressive passes, pressure metrics |

### Core Pipeline
```
StatsBomb Data → Feature Engineering → Percentile Ranking → Radar Profile
                                                         ↘ Cosine Similarity → Similar Players
                                                         ↘ Claude LLM → Scouting Report
```

## 📁 Project Structure

```
football_scout/
├── main.py                    # Entry point
├── requirements.txt
├── .env.example               # Environment variables template
│
├── app/
│   ├── __init__.py
│   └── routes.py              # Flask REST API endpoints
│
├── data/
│   ├── __init__.py
│   └── statsbomb_loader.py    # StatsBomb data fetcher & aggregator
│
├── models/
│   ├── __init__.py
│   ├── scouting_model.py      # PlayeRank-inspired scoring & similarity
│   └── llm_agent.py           # Claude-powered report generator
│
├── utils/
│   ├── __init__.py
│   └── visualizations.py      # Plotly radar, scatter, heatmap charts
│
├── static/
│   ├── css/main.css           # Dark tactical UI
│   └── js/main.js             # Frontend logic
│
├── templates/
│   └── index.html             # Single-page app
│
├── notebooks/
│   └── exploration.ipynb      # (optional) EDA notebook
│
└── tests/
    └── test_model.py          # Unit tests
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd football_scout
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

Get your API key at: https://console.anthropic.com

### 3. Run the App

```bash
python main.py
```

Open: http://localhost:5000

## 🎯 Features

### Scout Tab
- Select any player from loaded competition
- **Radar chart** — percentile profile vs position peers
- **xG vs Goals scatter** — attacking efficiency
- **Key stats panel** — goals, xG, passes, dribbles, tackles
- **AI Scouting Report** — Claude generates professional scout narrative
- **Similar Players** — cosine similarity recommendations
- **Ask the Scout** — conversational Q&A about any player

### Rankings Tab
- PlayeRank-inspired weighted scores
- Filter by position (FWD / MID / DEF / GK)
- Interactive bar chart + sortable table
- Click any player to view their full profile

### Compare Tab
- Head-to-head radar chart comparison
- LLM-generated comparative analysis
- Tactical fit assessment

### Analysis Tab
- Performance heatmap (top 15 players × key metrics)
- Full competition scatter plot

## 📊 Available Competitions (StatsBomb Open Data)

| Competition | Notes |
|---|---|
| La Liga | Messi era Barcelona |
| Premier League | Arsenal Invincibles |
| Champions League | Multiple seasons |
| FIFA World Cup | 2018/2022 |
| Women's World Cup | 2019/2023 |
| NWSL | Multiple seasons |

## 🔧 API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/competitions` | GET | List available competitions |
| `/api/load` | POST | Load competition data |
| `/api/players` | GET | List all players |
| `/api/player/<name>` | GET | Full player profile + charts |
| `/api/player/<name>/report` | GET | AI scouting report |
| `/api/rankings` | GET | Player rankings |
| `/api/compare` | POST | Compare two players |
| `/api/chat` | POST | Ask scout assistant |
| `/api/heatmap` | GET | Performance heatmap |
| `/api/scatter` | GET | Scatter plot data |
| `/health` | GET | System health check |

## 📖 References

- Pappalardo, L., et al. (2019). *PlayeRank: Data-driven Performance Evaluation and Player Ranking in Soccer.* ACM TIST.
- McHale, I., & Relton, S. (2018). *Identifying key performance indicators in football.* Journal of the Operational Research Society.
- Fernandez, J., et al. (2019). *Decomposing the Immeasurable Sport.* StatsBomb Conference.
- Goes, F., et al. (2021). *Modelling team performance in soccer using tactical features derived from position tracking data.* IMA Journal of Management Mathematics.
- StatsBomb Open Data: https://github.com/statsbomb/open-data
