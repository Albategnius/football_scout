"""
Flask Application Routes

REST API endpoints for the football scouting platform.
"""

from flask import Flask, jsonify, request, render_template, send_from_directory
from flask_cors import CORS
import logging
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.statsbomb_loader import StatsBombLoader
from models.scouting_model import ScoutingModel
from models.llm_agent import ScoutingLLMAgent
from utils.visualizations import (
    create_radar_chart, create_player_scatter,
    create_ranking_bar, create_stats_heatmap
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates"),
    static_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), "static"),
)
CORS(app)

# ── Globals ──────────────────────────────────────────────────────────────────
loader = StatsBombLoader()
scout_model = ScoutingModel()
llm_agent = ScoutingLLMAgent()
_model_fitted = False
_current_competition = None
_conversation_history = []


def _ensure_model(competition_name: str):
    """Load data and fit model for a competition."""
    global _model_fitted, _current_competition

    if _model_fitted and _current_competition == competition_name:
        return True

    logger.info(f"Loading data for: {competition_name}")
    df = loader.get_competition_player_stats(competition_name)

    if df.empty:
        logger.warning("No data returned.")
        return False

    # Filter players with enough data
    if "matches_played" in df.columns:
        df = df[df["matches_played"] >= 1]

    scout_model.fit(df)
    _model_fitted = True
    _current_competition = competition_name
    return True


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/competitions")
def get_competitions():
    return jsonify({"competitions": loader.get_available_competitions()})


@app.route("/api/load", methods=["POST"])
def load_competition():
    data = request.get_json()
    competition = data.get("competition")

    if not competition:
        return jsonify({"error": "competition required"}), 400

    success = _ensure_model(competition)
    if not success:
        return jsonify({"error": "Failed to load competition data"}), 500

    player_count = len(scout_model.player_df) if scout_model.player_df is not None else 0
    return jsonify({
        "success": True,
        "competition": competition,
        "player_count": player_count,
        "message": f"Loaded {player_count} players from {competition}",
    })


@app.route("/api/players")
def get_players():
    if not _model_fitted:
        return jsonify({"players": []})

    df = scout_model.player_df
    players = df["player"].dropna().unique().tolist()
    players.sort()
    return jsonify({"players": players})


@app.route("/api/player/<path:player_name>")
def get_player_profile(player_name):
    if not _model_fitted:
        return jsonify({"error": "Model not loaded"}), 400

    profile = scout_model.get_player_profile(player_name)
    if not profile:
        return jsonify({"error": f"Player '{player_name}' not found"}), 404

    similar = scout_model.find_similar_players(player_name, top_n=5)
    comparison = scout_model.get_position_percentile_comparison(player_name)

    # Build charts
    radar = create_radar_chart(
        player_name,
        profile.get("radar_labels", []),
        profile.get("radar_values", []),
        team=profile.get("team", ""),
    )

    scatter = {}
    df = scout_model.player_df
    if "xg_p90" in df.columns and "goals_p90" in df.columns:
        scatter = create_player_scatter(df, "xg_p90", "goals_p90", highlight_player=player_name)

    return jsonify({
        "profile": profile,
        "similar_players": similar,
        "comparison": comparison,
        "charts": {
            "radar": radar,
            "scatter": scatter,
        },
    })


@app.route("/api/player/<path:player_name>/report", methods=["GET"])
def get_scouting_report(player_name):
    if not _model_fitted:
        return jsonify({"error": "Model not loaded"}), 400

    profile = scout_model.get_player_profile(player_name)
    if not profile:
        return jsonify({"error": "Player not found"}), 404

    similar = scout_model.find_similar_players(player_name, top_n=5)
    comparison = scout_model.get_position_percentile_comparison(player_name)

    report = llm_agent.generate_scouting_report(profile, similar, comparison)
    return jsonify({"player": player_name, "report": report})


@app.route("/api/rankings")
def get_rankings():
    if not _model_fitted:
        return jsonify({"error": "Model not loaded"}), 400

    position = request.args.get("position", "All")
    top_n = int(request.args.get("top_n", 20))

    ranked = scout_model.rank_players(position_group=position, top_n=top_n)

    if ranked.empty:
        return jsonify({"rankings": [], "chart": {}})

    chart = create_ranking_bar(ranked)

    return jsonify({
        "rankings": ranked.to_dict(orient="records"),
        "chart": chart,
    })


@app.route("/api/heatmap")
def get_heatmap():
    if not _model_fitted:
        return jsonify({"error": "Model not loaded"}), 400

    position = request.args.get("position", "All")
    df = scout_model.player_df.copy()

    if position != "All":
        df = df[df["position_group"] == position]

    # Score each player
    scores = []
    for _, row in df.iterrows():
        p = scout_model.get_player_profile(row["player"])
        scores.append(p.get("overall_score", 0))

    df["scouting_score"] = scores
    df = df.sort_values("scouting_score", ascending=False).head(15)

    metrics = ["goals_p90", "xg_p90", "passes_p90", "dribbles_p90", "tackles_p90", "progressive_passes_p90"]
    chart = create_stats_heatmap(df, metrics)

    return jsonify({"chart": chart})


@app.route("/api/compare", methods=["POST"])
def compare_players():
    if not _model_fitted:
        return jsonify({"error": "Model not loaded"}), 400

    data = request.get_json()
    p1 = data.get("player1")
    p2 = data.get("player2")

    if not p1 or not p2:
        return jsonify({"error": "Both player1 and player2 required"}), 400

    profile1 = scout_model.get_player_profile(p1)
    profile2 = scout_model.get_player_profile(p2)

    if not profile1 or not profile2:
        return jsonify({"error": "One or both players not found"}), 404

    comparison_text = llm_agent.compare_players(profile1, profile2)

    # Combined radar
    radar1 = create_radar_chart(p1, profile1.get("radar_labels", []), profile1.get("radar_values", []))
    radar2 = create_radar_chart(p2, profile2.get("radar_labels", []), profile2.get("radar_values", []))

    return jsonify({
        "player1": profile1,
        "player2": profile2,
        "comparison_text": comparison_text,
        "charts": {"radar1": radar1, "radar2": radar2},
    })


@app.route("/api/chat", methods=["POST"])
def chat():
    global _conversation_history

    if not _model_fitted:
        return jsonify({"error": "Model not loaded"}), 400

    data = request.get_json()
    question = data.get("question", "")
    player_name = data.get("player")

    if not question:
        return jsonify({"error": "Question required"}), 400

    player_data = {}
    if player_name:
        player_data = scout_model.get_player_profile(player_name) or {}

    response = llm_agent.answer_scouting_question(question, player_data, _conversation_history)

    _conversation_history.append({"role": "user", "content": question})
    _conversation_history.append({"role": "assistant", "content": response})

    if len(_conversation_history) > 20:
        _conversation_history = _conversation_history[-20:]

    return jsonify({"response": response})


@app.route("/api/scatter")
def get_scatter():
    if not _model_fitted:
        return jsonify({"error": "Model not loaded"}), 400

    x_col = request.args.get("x", "xg_p90")
    y_col = request.args.get("y", "goals_p90")
    highlight = request.args.get("highlight")

    df = scout_model.player_df
    chart = create_player_scatter(df, x_col, y_col, highlight_player=highlight)

    return jsonify({"chart": chart})


@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "model_loaded": _model_fitted,
        "competition": _current_competition,
        "llm_available": llm_agent._is_available(),
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
