"""
Unit Tests for Football Scout Platform
"""

import sys
import os
import pandas as pd
import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.scouting_model import ScoutingModel, infer_position_group, POSITION_METRICS


# ── Fixtures ──────────────────────────────────────────────

def make_sample_df(n=20) -> pd.DataFrame:
    """Create a small synthetic player DataFrame for testing."""
    np.random.seed(42)
    positions = ["Forward", "Midfielder", "Defender", "Goalkeeper"] * (n // 4)
    data = {
        "player": [f"Player_{i}" for i in range(n)],
        "team": [f"Team_{i % 5}" for i in range(n)],
        "position": positions[:n],
        "matches_played": np.random.randint(3, 15, n),
        "goals": np.random.randint(0, 10, n).astype(float),
        "xg": np.random.uniform(0, 5, n),
        "shots": np.random.randint(0, 30, n).astype(float),
        "passes": np.random.randint(50, 500, n).astype(float),
        "passes_complete": np.random.randint(40, 400, n).astype(float),
        "progressive_passes": np.random.randint(0, 50, n).astype(float),
        "dribbles": np.random.randint(0, 20, n).astype(float),
        "tackles": np.random.randint(0, 30, n).astype(float),
        "interceptions": np.random.randint(0, 15, n).astype(float),
        "pressure": np.random.randint(0, 50, n).astype(float),
        "clearances": np.random.randint(0, 20, n).astype(float),
        "goals_p90": np.random.uniform(0, 1, n),
        "xg_p90": np.random.uniform(0, 0.8, n),
        "shots_p90": np.random.uniform(0, 3, n),
        "passes_p90": np.random.uniform(10, 80, n),
        "dribbles_p90": np.random.uniform(0, 3, n),
        "tackles_p90": np.random.uniform(0, 4, n),
        "progressive_passes_p90": np.random.uniform(0, 5, n),
        "pass_completion_rate": np.random.uniform(60, 95, n),
        "xg_per_shot": np.random.uniform(0.05, 0.3, n),
        "minutes_played": np.random.uniform(200, 2000, n),
    }
    return pd.DataFrame(data)


# ── Tests ─────────────────────────────────────────────────

class TestPositionMapping:
    def test_forward_mapping(self):
        assert infer_position_group("Center Forward") == "Forward"
        assert infer_position_group("Left Winger") == "Forward"

    def test_midfielder_mapping(self):
        assert infer_position_group("Central Midfield") == "Midfielder"
        assert infer_position_group("Defensive Midfield") == "Midfielder"

    def test_defender_mapping(self):
        assert infer_position_group("Center Back") == "Defender"
        assert infer_position_group("Right Back") == "Defender"

    def test_goalkeeper_mapping(self):
        assert infer_position_group("Goalkeeper") == "Goalkeeper"

    def test_unknown_fallback(self):
        assert infer_position_group("Unknown Role") == "Unknown"


class TestScoutingModel:
    def setup_method(self):
        self.df = make_sample_df(20)
        self.model = ScoutingModel()

    def test_fit(self):
        self.model.fit(self.df)
        assert self.model._is_fitted
        assert self.model.player_df is not None
        assert len(self.model.player_df) == 20

    def test_player_profile(self):
        self.model.fit(self.df)
        profile = self.model.get_player_profile("Player_0")
        assert profile
        assert "overall_score" in profile
        assert 0 <= profile["overall_score"] <= 100
        assert "radar_values" in profile
        assert len(profile["radar_values"]) > 0

    def test_similar_players(self):
        self.model.fit(self.df)
        similar = self.model.find_similar_players("Player_0", top_n=3)
        assert len(similar) <= 3
        for sp in similar:
            assert sp["player"] != "Player_0"
            assert 0 <= sp["similarity_score"] <= 100

    def test_rankings(self):
        self.model.fit(self.df)
        ranked = self.model.rank_players(top_n=10)
        assert len(ranked) <= 10
        assert "scouting_score" in ranked.columns
        # Should be sorted descending
        scores = ranked["scouting_score"].tolist()
        assert scores == sorted(scores, reverse=True)

    def test_position_filter_rankings(self):
        self.model.fit(self.df)
        ranked = self.model.rank_players(position_group="Forward", top_n=10)
        assert all(ranked["position_group"] == "Forward")

    def test_comparison(self):
        self.model.fit(self.df)
        comp = self.model.get_position_percentile_comparison("Player_0")
        assert isinstance(comp, dict)

    def test_model_not_fitted_error(self):
        model = ScoutingModel()
        with pytest.raises(RuntimeError):
            model.get_player_profile("Player_0")

    def test_unknown_player(self):
        self.model.fit(self.df)
        profile = self.model.get_player_profile("Nonexistent Player")
        assert profile == {}


class TestPositionMetrics:
    def test_all_groups_defined(self):
        for group in ["Forward", "Midfielder", "Defender", "Goalkeeper", "Unknown"]:
            assert group in POSITION_METRICS

    def test_weights_match_metrics(self):
        for group, config in POSITION_METRICS.items():
            assert len(config["metrics"]) == len(config["weights"]), f"Mismatch in {group}"
            assert len(config["metrics"]) == len(config["labels"]), f"Label mismatch in {group}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
