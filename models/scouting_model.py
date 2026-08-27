"""
Football Player Scouting Model

Methodology based on:
- Pappalardo et al. (2019) - "PlayeRank: Data-driven Performance Evaluation and Player Ranking"
- McHale & Relton (2018) - "Identifying key performance indicators in football"
- Fernandez et al. (2019) - "Decomposing the Immeasurable Sport" (StatsBomb)
- Goes et al. (2021) - "Modelling team performance in soccer using tactical features"

Core approach:
1. Feature engineering per position role
2. Percentile ranking (z-score normalization)
3. Radar chart profiles
4. Similarity search using cosine similarity
5. LLM narrative generation
"""

import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.decomposition import PCA
import logging

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Position-specific KPI definitions
# Based on McHale & Relton (2018) framework
# ─────────────────────────────────────────────

POSITION_METRICS = {
    "Forward": {
        "metrics": ["goals_p90", "xg_p90", "shots_p90", "dribbles_p90", "xg_per_shot", "progressive_passes_p90"],
        "labels": ["Goals/90", "xG/90", "Shots/90", "Dribbles/90", "xG/Shot", "Prog Passes/90"],
        "weights": [3.0, 2.5, 1.5, 1.5, 2.0, 1.0],
    },
    "Midfielder": {
        "metrics": ["passes_p90", "pass_completion_rate", "progressive_passes_p90", "dribbles_p90", "tackles_p90", "goals_p90"],
        "labels": ["Passes/90", "Pass %", "Prog Passes/90", "Dribbles/90", "Tackles/90", "Goals/90"],
        "weights": [2.0, 2.0, 2.5, 1.5, 2.0, 1.5],
    },
    "Defender": {
        "metrics": ["tackles_p90", "interceptions", "clearances", "passes_p90", "pass_completion_rate", "pressure"],
        "labels": ["Tackles/90", "Interceptions", "Clearances", "Passes/90", "Pass %", "Pressures"],
        "weights": [3.0, 2.5, 2.0, 1.5, 1.5, 1.5],
    },
    "Goalkeeper": {
        "metrics": ["passes_p90", "pass_completion_rate", "clearances", "tackles_p90"],
        "labels": ["Passes/90", "Pass %", "Clearances", "Tackles/90"],
        "weights": [2.0, 2.0, 2.5, 1.5],
    },
    "Unknown": {
        "metrics": ["goals_p90", "xg_p90", "passes_p90", "dribbles_p90", "tackles_p90", "progressive_passes_p90"],
        "labels": ["Goals/90", "xG/90", "Passes/90", "Dribbles/90", "Tackles/90", "Prog Passes/90"],
        "weights": [2.0, 2.0, 2.0, 1.5, 1.5, 2.0],
    },
}


def infer_position_group(position_str: str) -> str:
    """Map raw StatsBomb position to simplified group."""
    pos = str(position_str).lower()
    if any(k in pos for k in ["forward", "striker", "winger", "attack"]):
        return "Forward"
    if any(k in pos for k in ["midfield", "center mid", "defensive mid", "attacking mid"]):
        return "Midfielder"
    if any(k in pos for k in ["back", "defend", "center back", "sweeper"]):
        return "Defender"
    if "keeper" in pos or "goalkeeper" in pos:
        return "Goalkeeper"
    return "Unknown"


class ScoutingModel:
    """
    Core scouting engine implementing PlayeRank-inspired methodology.

    Paper reference:
    Pappalardo, L., et al. (2019). PlayeRank: Data-driven Performance Evaluation
    and Player Ranking in Soccer. ACM TIST.
    """

    def __init__(self):
        self.scaler = StandardScaler()
        self.player_df = None
        self.feature_matrix = None
        self.similarity_matrix = None
        self._is_fitted = False

    def fit(self, player_df: pd.DataFrame) -> "ScoutingModel":
        """
        Fit the scouting model on aggregated player data.

        Steps:
        1. Clean and filter data
        2. Build feature matrix
        3. Scale features
        4. Compute similarity matrix
        """
        df = player_df.copy()

        # Add position group
        df["position_group"] = df["position"].apply(infer_position_group)

        # Fill NaN with 0
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        df[numeric_cols] = df[numeric_cols].fillna(0)

        self.player_df = df.reset_index(drop=True)

        # Build feature matrix using all numeric columns
        feature_cols = [c for c in numeric_cols if c not in ["match_id", "matches_played"]]
        feature_cols = [c for c in feature_cols if c in df.columns]

        self.feature_cols = feature_cols
        X = df[feature_cols].values

        self.feature_matrix = self.scaler.fit_transform(X)
        self.similarity_matrix = cosine_similarity(self.feature_matrix)
        self._is_fitted = True

        logger.info(f"ScoutingModel fitted with {len(df)} players, {len(feature_cols)} features")
        return self

    def get_player_profile(self, player_name: str) -> dict:
        """
        Build a detailed player profile with percentile ranks.

        Per PlayeRank methodology: each metric is converted to a 0-100 percentile
        relative to players in the same position group.
        """
        if not self._is_fitted:
            raise RuntimeError("Model not fitted. Call fit() first.")

        df = self.player_df
        player_row = df[df["player"] == player_name]

        if player_row.empty:
            return {}

        player_row = player_row.iloc[0]
        position_group = player_row.get("position_group", "Unknown")
        position_config = POSITION_METRICS.get(position_group, POSITION_METRICS["Unknown"])

        # Compute percentile ranks within position group
        same_pos = df[df["position_group"] == position_group]
        percentiles = {}

        for metric in position_config["metrics"]:
            if metric in df.columns:
                val = player_row.get(metric, 0)
                rank = (same_pos[metric] < val).sum() / max(len(same_pos) - 1, 1) * 100
                percentiles[metric] = round(float(rank), 1)
            else:
                percentiles[metric] = 0.0

        # Raw stats
        raw_stats = {}
        for col in self.feature_cols:
            if col in player_row.index:
                raw_stats[col] = round(float(player_row[col]), 2)

        # Overall score = weighted average of percentiles (PlayeRank approach)
        weights = position_config["weights"]
        metric_percentiles = [percentiles.get(m, 0) for m in position_config["metrics"]]
        overall_score = sum(p * w for p, w in zip(metric_percentiles, weights)) / sum(weights)

        return {
            "player": player_name,
            "team": player_row.get("team", "Unknown"),
            "position": player_row.get("position", "Unknown"),
            "position_group": position_group,
            "matches_played": int(player_row.get("matches_played", 0)),
            "overall_score": round(float(overall_score), 1),
            "radar_metrics": position_config["metrics"],
            "radar_labels": position_config["labels"],
            "radar_values": [percentiles.get(m, 0) for m in position_config["metrics"]],
            "percentiles": percentiles,
            "raw_stats": raw_stats,
        }

    def find_similar_players(self, player_name: str, top_n: int = 5) -> list:
        """
        Find similar players using cosine similarity on scaled feature vectors.

        Approach mirrors Fernandez et al. (2019) embedding-based comparison.
        """
        if not self._is_fitted:
            raise RuntimeError("Model not fitted.")

        df = self.player_df
        player_idx_list = df[df["player"] == player_name].index.tolist()

        if not player_idx_list:
            return []

        player_idx = player_idx_list[0]
        sims = self.similarity_matrix[player_idx]

        # Sort by similarity, exclude self
        similar_indices = np.argsort(sims)[::-1]
        similar_indices = [i for i in similar_indices if i != player_idx][:top_n]

        results = []
        for idx in similar_indices:
            row = df.iloc[idx]
            results.append({
                "player": row["player"],
                "team": row.get("team", "Unknown"),
                "position": row.get("position", "Unknown"),
                "similarity_score": round(float(sims[idx]) * 100, 1),
                "overall_score": round(float(self.get_player_profile(row["player"]).get("overall_score", 0)), 1),
            })

        return results

    def rank_players(self, position_group: str = None, top_n: int = 20) -> pd.DataFrame:
        """
        Rank players by overall scouting score.

        Implements weighted KPI ranking from McHale & Relton (2018).
        """
        if not self._is_fitted:
            raise RuntimeError("Model not fitted.")

        df = self.player_df.copy()

        if position_group and position_group != "All":
            df = df[df["position_group"] == position_group].copy()

        scores = []
        for _, row in df.iterrows():
            profile = self.get_player_profile(row["player"])
            scores.append(profile.get("overall_score", 0))

        df["scouting_score"] = scores
        ranked = df.sort_values("scouting_score", ascending=False).head(top_n)

        return ranked[["player", "team", "position_group", "scouting_score",
                        "matches_played", "goals", "xg", "passes_p90",
                        "tackles_p90"]].reset_index(drop=True)

    def get_position_percentile_comparison(self, player_name: str) -> dict:
        """
        Compare player to position group average.
        Used for gap analysis in scouting reports.
        """
        if not self._is_fitted:
            return {}

        df = self.player_df
        player_row = df[df["player"] == player_name]
        if player_row.empty:
            return {}

        position_group = player_row.iloc[0]["position_group"]
        same_pos = df[df["position_group"] == position_group]
        config = POSITION_METRICS.get(position_group, POSITION_METRICS["Unknown"])

        comparison = {}
        for metric in config["metrics"]:
            if metric in df.columns:
                player_val = float(player_row.iloc[0].get(metric, 0))
                group_mean = float(same_pos[metric].mean())
                group_std = float(same_pos[metric].std())
                comparison[metric] = {
                    "player_value": round(player_val, 2),
                    "group_mean": round(group_mean, 2),
                    "group_std": round(group_std, 2),
                    "z_score": round((player_val - group_mean) / max(group_std, 0.001), 2),
                }

        return comparison
