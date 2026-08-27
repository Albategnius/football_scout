"""
Visualization Utilities

Generates radar charts, scatter plots, and comparison visualizations
for the football scouting dashboard.
"""

import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np
import json


def create_radar_chart(player_name: str, labels: list, values: list, team: str = "") -> dict:
    """
    Create a radar/spider chart for player KPI profile.

    Approach: percentile-based radar following Wyscout/StatsBomb radar conventions.
    Values are 0-100 percentile ranks.
    """
    # Close the radar loop
    labels_closed = labels + [labels[0]]
    values_closed = values + [values[0]]

    fig = go.Figure()

    # Background rings
    for ring in [25, 50, 75]:
        ring_vals = [ring] * (len(labels) + 1)
        fig.add_trace(go.Scatterpolar(
            r=ring_vals,
            theta=labels_closed,
            mode="lines",
            line=dict(color="rgba(255,255,255,0.08)", width=1),
            showlegend=False,
            hoverinfo="skip",
        ))

    # Player area
    fig.add_trace(go.Scatterpolar(
        r=values_closed,
        theta=labels_closed,
        fill="toself",
        fillcolor="rgba(0, 255, 136, 0.15)",
        line=dict(color="#00ff88", width=2.5),
        name=player_name,
        hovertemplate="%{theta}: %{r:.0f}th percentile<extra></extra>",
    ))

    fig.update_layout(
        polar=dict(
            bgcolor="rgba(15, 15, 30, 0.8)",
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickfont=dict(color="rgba(255,255,255,0.4)", size=9),
                gridcolor="rgba(255,255,255,0.06)",
                linecolor="rgba(255,255,255,0.1)",
            ),
            angularaxis=dict(
                tickfont=dict(color="white", size=11),
                gridcolor="rgba(255,255,255,0.1)",
                linecolor="rgba(255,255,255,0.2)",
            ),
        ),
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=40, r=40, t=40, b=40),
        height=380,
        title=dict(
            text=f"<b>{player_name}</b><br><sub>{team}</sub>",
            font=dict(color="white", size=14),
            x=0.5,
        ),
    )

    return json.loads(fig.to_json())


def create_player_scatter(df: pd.DataFrame, x_col: str, y_col: str,
                           highlight_player: str = None) -> dict:
    """
    Create a scatter plot for comparing players on two metrics.
    """
    df = df.copy().fillna(0)
    df["color"] = df["player"].apply(
        lambda p: "#00ff88" if p == highlight_player else "#4a9eff"
    )
    df["size"] = df["player"].apply(lambda p: 16 if p == highlight_player else 8)
    df["opacity"] = df["player"].apply(lambda p: 1.0 if p == highlight_player else 0.6)

    fig = go.Figure()

    # Non-highlighted players
    others = df[df["player"] != highlight_player] if highlight_player else df
    fig.add_trace(go.Scatter(
        x=others.get(x_col, pd.Series()),
        y=others.get(y_col, pd.Series()),
        mode="markers",
        marker=dict(color="#4a9eff", size=7, opacity=0.5),
        text=others.get("player", pd.Series()),
        hovertemplate="<b>%{text}</b><br>" + f"{x_col}: %{{x:.2f}}<br>{y_col}: %{{y:.2f}}<extra></extra>",
        name="Other Players",
    ))

    # Highlighted player
    if highlight_player:
        hp = df[df["player"] == highlight_player]
        if not hp.empty:
            fig.add_trace(go.Scatter(
                x=hp.get(x_col, pd.Series()),
                y=hp.get(y_col, pd.Series()),
                mode="markers+text",
                marker=dict(color="#00ff88", size=14, symbol="star"),
                text=hp.get("player", pd.Series()),
                textposition="top center",
                textfont=dict(color="#00ff88", size=11),
                hovertemplate="<b>%{text}</b><br>" + f"{x_col}: %{{x:.2f}}<br>{y_col}: %{{y:.2f}}<extra></extra>",
                name=highlight_player,
            ))

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15,15,30,0.8)",
        xaxis=dict(
            title=x_col.replace("_", " ").title(),
            gridcolor="rgba(255,255,255,0.05)",
            color="rgba(255,255,255,0.7)",
        ),
        yaxis=dict(
            title=y_col.replace("_", " ").title(),
            gridcolor="rgba(255,255,255,0.05)",
            color="rgba(255,255,255,0.7)",
        ),
        height=350,
        showlegend=False,
        margin=dict(l=50, r=20, t=20, b=50),
    )

    return json.loads(fig.to_json())


def create_ranking_bar(ranked_df: pd.DataFrame, score_col: str = "scouting_score") -> dict:
    """Create horizontal bar chart of player rankings."""
    df = ranked_df.head(15).copy()
    df = df.sort_values(score_col, ascending=True)

    colors = ["#00ff88" if s > 70 else "#4a9eff" if s > 50 else "#ff6b6b"
              for s in df[score_col]]

    fig = go.Figure(go.Bar(
        x=df[score_col],
        y=df["player"],
        orientation="h",
        marker=dict(
            color=colors,
            line=dict(color="rgba(255,255,255,0.1)", width=0.5),
        ),
        text=df[score_col].round(1).astype(str),
        textposition="outside",
        textfont=dict(color="white", size=10),
        hovertemplate="<b>%{y}</b><br>Score: %{x:.1f}<extra></extra>",
    ))

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15,15,30,0.8)",
        xaxis=dict(
            range=[0, 110],
            gridcolor="rgba(255,255,255,0.05)",
            color="rgba(255,255,255,0.7)",
            title="Scouting Score",
        ),
        yaxis=dict(color="white", tickfont=dict(size=10)),
        height=400,
        margin=dict(l=120, r=60, t=20, b=40),
        showlegend=False,
    )

    return json.loads(fig.to_json())


def create_stats_heatmap(df: pd.DataFrame, metrics: list, top_n: int = 15) -> dict:
    """Create a heatmap comparing top players across key metrics."""
    df = df.head(top_n).copy()
    available = [m for m in metrics if m in df.columns]

    if not available:
        return {}

    # Normalize each metric to 0-100
    normalized = df[available].copy()
    for col in available:
        col_min = normalized[col].min()
        col_max = normalized[col].max()
        if col_max > col_min:
            normalized[col] = (normalized[col] - col_min) / (col_max - col_min) * 100
        else:
            normalized[col] = 50

    fig = go.Figure(go.Heatmap(
        z=normalized.values,
        x=[m.replace("_", " ").title() for m in available],
        y=df["player"].tolist(),
        colorscale=[[0, "#0d1117"], [0.5, "#1a3a5c"], [1, "#00ff88"]],
        text=df[available].round(2).values,
        hovertemplate="Player: %{y}<br>Metric: %{x}<br>Value: %{text}<extra></extra>",
        showscale=True,
        colorbar=dict(
            tickfont=dict(color="white"),
            outlinecolor="rgba(255,255,255,0.2)",
        ),
    ))

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(color="white", tickangle=-30),
        yaxis=dict(color="white"),
        height=420,
        margin=dict(l=120, r=40, t=20, b=80),
    )

    return json.loads(fig.to_json())
