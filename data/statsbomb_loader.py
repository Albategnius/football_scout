"""
StatsBomb Data Loader
Handles fetching and caching StatsBomb open data
"""

import pandas as pd
import numpy as np
from statsbombpy import sb
import logging
from functools import lru_cache
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class StatsBombLoader:
    """
    Loads and preprocesses StatsBomb open data.
    References: StatsBomb Open Data - https://github.com/statsbomb/open-data
    """

    COMPETITION_MAP = {
        "La Liga": {"competition_id": 11, "season_id": 90},
        "Premier League": {"competition_id": 2, "season_id": 27},
        "Champions League": {"competition_id": 16, "season_id": 90},
        "NWSL": {"competition_id": 49, "season_id": 3},
        "FIFA World Cup": {"competition_id": 43, "season_id": 3},
        "Women's World Cup": {"competition_id": 72, "season_id": 30},
    }

    def __init__(self):
        self._cache = {}
        self._competitions = None

    def get_available_competitions(self) -> list:
        """Return list of available competitions."""
        return list(self.COMPETITION_MAP.keys())

    def get_competition_matches(self, competition_name: str) -> pd.DataFrame:
        """Fetch matches for a given competition."""
        if competition_name not in self.COMPETITION_MAP:
            raise ValueError(f"Competition '{competition_name}' not available.")

        comp = self.COMPETITION_MAP[competition_name]
        cache_key = f"matches_{competition_name}"

        if cache_key not in self._cache:
            try:
                matches = sb.matches(
                    competition_id=comp["competition_id"],
                    season_id=comp["season_id"]
                )
                self._cache[cache_key] = matches
                logger.info(f"Loaded {len(matches)} matches for {competition_name}")
            except Exception as e:
                logger.error(f"Error loading matches: {e}")
                return pd.DataFrame()

        return self._cache[cache_key]

    def get_match_events(self, match_id: int) -> pd.DataFrame:
        """Fetch all events for a specific match."""
        cache_key = f"events_{match_id}"

        if cache_key not in self._cache:
            try:
                events = sb.events(match_id=match_id)
                self._cache[cache_key] = events
            except Exception as e:
                logger.error(f"Error loading events for match {match_id}: {e}")
                return pd.DataFrame()

        return self._cache[cache_key]

    def get_player_events(self, competition_name: str, player_name: str) -> pd.DataFrame:
        """Aggregate all events for a player across a competition."""
        matches = self.get_competition_matches(competition_name)
        if matches.empty:
            return pd.DataFrame()

        all_events = []
        match_ids = matches["match_id"].tolist()[:20]  # Limit for performance

        for match_id in match_ids:
            events = self.get_match_events(match_id)
            if not events.empty and "player" in events.columns:
                player_events = events[events["player"] == player_name]
                if not player_events.empty:
                    all_events.append(player_events)

        if all_events:
            return pd.concat(all_events, ignore_index=True)
        return pd.DataFrame()

    def get_competition_player_stats(self, competition_name: str) -> pd.DataFrame:
        """
        Aggregate player statistics for an entire competition.
        This is the core data aggregation step for scouting analysis.
        """
        cache_key = f"player_stats_{competition_name}"

        if cache_key in self._cache:
            return self._cache[cache_key]

        matches = self.get_competition_matches(competition_name)
        if matches.empty:
            return pd.DataFrame()

        all_stats = []
        match_ids = matches["match_id"].tolist()[:15]  # Limit for performance

        logger.info(f"Aggregating stats for {len(match_ids)} matches...")

        for match_id in match_ids:
            events = self.get_match_events(match_id)
            if events.empty:
                continue

            players = events["player"].dropna().unique()

            for player in players:
                pe = events[events["player"] == player]
                stats = self._compute_player_stats(pe, player, match_id)
                if stats:
                    all_stats.append(stats)

        if not all_stats:
            return pd.DataFrame()

        df = pd.DataFrame(all_stats)
        df = self._aggregate_player_stats(df)
        self._cache[cache_key] = df
        return df

    def _compute_player_stats(self, player_events: pd.DataFrame, player_name: str, match_id: int) -> dict:
        """Compute per-match statistics for a player."""
        try:
            pe = player_events.copy()

            # Basic info
            team = pe["team"].iloc[0] if "team" in pe.columns else "Unknown"
            position = pe["position"].iloc[0] if "position" in pe.columns else "Unknown"

            # Event type counts
            event_types = pe["type"].value_counts() if "type" in pe.columns else pd.Series()

            # Shots
            shots = pe[pe["type"] == "Shot"] if "type" in pe.columns else pd.DataFrame()
            goals = shots[shots.get("shot_outcome", pd.Series()) == "Goal"] if not shots.empty else pd.DataFrame()

            # Passes
            passes = pe[pe["type"] == "Pass"] if "type" in pe.columns else pd.DataFrame()

            # Dribbles
            dribbles = pe[pe["type"] == "Dribble"] if "type" in pe.columns else pd.DataFrame()

            # Tackles & pressure
            tackles = event_types.get("Tackle", 0)
            pressure = event_types.get("Pressure", 0)
            interceptions = event_types.get("Interception", 0)

            # xG
            xg = 0
            if not shots.empty and "shot_statsbomb_xg" in shots.columns:
                xg = shots["shot_statsbomb_xg"].sum()

            # Pass completion
            pass_complete = 0
            if not passes.empty and "pass_outcome" in passes.columns:
                pass_complete = passes["pass_outcome"].isna().sum()

            # Progressive passes (ball moved forward >10 yards)
            prog_passes = 0
            if not passes.empty and "pass_end_location" in passes.columns and "location" in passes.columns:
                try:
                    locs = passes["location"].apply(lambda x: x if isinstance(x, list) else [0, 0])
                    end_locs = passes["pass_end_location"].apply(lambda x: x if isinstance(x, list) else [0, 0])
                    prog_passes = sum(
                        end[0] - start[0] > 10
                        for start, end in zip(locs, end_locs)
                        if isinstance(start, list) and isinstance(end, list)
                    )
                except Exception:
                    pass

            return {
                "player": player_name,
                "team": team,
                "position": str(position),
                "match_id": match_id,
                "minutes_played": len(pe) / 3,  # Approximate
                "shots": len(shots),
                "goals": len(goals) if not goals.empty else 0,
                "xg": round(float(xg), 3),
                "passes": len(passes),
                "passes_complete": int(pass_complete),
                "progressive_passes": int(prog_passes),
                "dribbles": event_types.get("Dribble", 0),
                "tackles": int(tackles),
                "pressure": int(pressure),
                "interceptions": int(interceptions),
                "ball_receipts": event_types.get("Ball Receipt*", 0),
                "carries": event_types.get("Carry", 0),
                "clearances": event_types.get("Clearance", 0),
                "fouls_committed": event_types.get("Foul Committed", 0),
            }
        except Exception as e:
            logger.warning(f"Error computing stats for {player_name}: {e}")
            return {}

    def _aggregate_player_stats(self, df: pd.DataFrame) -> pd.DataFrame:
        """Aggregate per-match stats into per-player totals/averages."""
        numeric_cols = [
            "minutes_played", "shots", "goals", "xg", "passes",
            "passes_complete", "progressive_passes", "dribbles",
            "tackles", "pressure", "interceptions", "ball_receipts",
            "carries", "clearances", "fouls_committed"
        ]

        agg_dict = {col: "sum" for col in numeric_cols if col in df.columns}
        agg_dict["team"] = "first"
        agg_dict["position"] = "first"
        agg_dict["match_id"] = "count"

        grouped = df.groupby("player").agg(agg_dict).reset_index()
        grouped.rename(columns={"match_id": "matches_played"}, inplace=True)

        # Per 90 stats
        if "minutes_played" in grouped.columns:
            p90 = grouped["minutes_played"].clip(lower=1) / 90
            for col in ["goals", "xg", "shots", "passes", "dribbles", "tackles", "progressive_passes"]:
                if col in grouped.columns:
                    grouped[f"{col}_p90"] = (grouped[col] / p90).round(2)

        # Pass completion rate
        if "passes" in grouped.columns and "passes_complete" in grouped.columns:
            grouped["pass_completion_rate"] = (
                grouped["passes_complete"] / grouped["passes"].clip(lower=1) * 100
            ).round(1)

        # xG per shot
        if "shots" in grouped.columns and "xg" in grouped.columns:
            grouped["xg_per_shot"] = (grouped["xg"] / grouped["shots"].clip(lower=1)).round(3)

        return grouped
