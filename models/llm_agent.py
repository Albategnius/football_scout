"""
LLM-Powered Scouting Report Generator

Uses Anthropic Claude to generate natural language scouting reports
based on quantitative player data and percentile profiles.

Methodology reference:
- Bornn et al. (2017) - "The Role of Expected Goals in Understanding Match Outcomes"
- Combining statistical evidence with domain narrative (McHale & Relton, 2018)
"""

import anthropic
import json
import os
import logging

logger = logging.getLogger(__name__)


class ScoutingLLMAgent:
    """
    Claude-powered agent for generating football scouting reports.

    Implements prompt engineering patterns to translate statistical
    profiles into professional scouting language.
    """

    MODEL = "claude-sonnet-4-20250514"

    def __init__(self):
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        self.client = anthropic.Anthropic(api_key=api_key) if api_key else None

    def _is_available(self) -> bool:
        return self.client is not None

    def generate_scouting_report(self, profile: dict, similar_players: list, comparison: dict) -> str:
        """
        Generate a professional scouting report using LLM.

        Prompt follows a structured scouting template with:
        - Player overview
        - Strengths and weaknesses
        - Comparable players
        - Recommendation
        """
        if not self._is_available():
            return self._fallback_report(profile, similar_players)

        # Build context
        metrics_text = self._format_metrics(profile, comparison)
        similar_text = self._format_similar(similar_players)

        system_prompt = """You are an elite football scout with 20 years of experience at top European clubs.
You write concise, data-driven scouting reports that translate statistics into actionable insights.
Your reports are professional, precise, and structured.
Always cite specific statistics from the data provided.
Use football terminology naturally (e.g., pressing triggers, third man combinations, defensive shape).
"""

        user_prompt = f"""Write a detailed scouting report for {profile['player']}.

PLAYER DATA:
- Club: {profile.get('team', 'Unknown')}
- Position: {profile.get('position', 'Unknown')} ({profile.get('position_group', 'Unknown')})
- Matches Analyzed: {profile.get('matches_played', 0)}
- Overall Scouting Score: {profile.get('overall_score', 0)}/100

PERCENTILE RANKINGS (vs players in same position):
{metrics_text}

COMPARABLE PLAYERS:
{similar_text}

POSITION GROUP COMPARISON:
{self._format_comparison(comparison)}

Write a scouting report with these sections:
1. **Executive Summary** (2-3 sentences, include overall score and key strength)
2. **Technical Profile** (attacking and defensive contributions, specific numbers)
3. **Key Strengths** (2-3 bullet points with data evidence)
4. **Areas for Development** (1-2 bullet points, constructive)
5. **Similar Players** (brief reference to comparable players and what we can learn)
6. **Recommendation** (Clear acquisition recommendation with context: starter, squad depth, future project)

Keep the report under 400 words. Be specific with numbers. Write as a professional scout would."""

        try:
            response = self.client.messages.create(
                model=self.MODEL,
                max_tokens=800,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}]
            )
            return response.content[0].text
        except Exception as e:
            logger.error(f"LLM report generation failed: {e}")
            return self._fallback_report(profile, similar_players)

    def answer_scouting_question(self, question: str, player_data: dict, conversation_history: list) -> str:
        """
        Answer natural language scouting questions about a player.
        Implements a conversational scouting assistant.
        """
        if not self._is_available():
            return "LLM not available. Please set ANTHROPIC_API_KEY environment variable."

        system_prompt = """You are a football analytics expert and scout assistant.
You answer questions about player performance based on provided statistical data.
Be concise, data-driven, and use football terminology.
If data is insufficient to answer definitively, say so clearly.
"""

        context = f"""CURRENT PLAYER DATA:
Player: {player_data.get('player', 'Unknown')}
Team: {player_data.get('team', 'Unknown')}
Position: {player_data.get('position_group', 'Unknown')}
Overall Score: {player_data.get('overall_score', 0)}/100

Percentiles: {json.dumps(player_data.get('percentiles', {}), indent=2)}
Raw Stats: {json.dumps(player_data.get('raw_stats', {}), indent=2)}
"""

        messages = []
        for msg in conversation_history[-6:]:  # Keep last 3 turns
            messages.append({"role": msg["role"], "content": msg["content"]})

        messages.append({
            "role": "user",
            "content": f"{context}\n\nQuestion: {question}"
        })

        try:
            response = self.client.messages.create(
                model=self.MODEL,
                max_tokens=400,
                system=system_prompt,
                messages=messages
            )
            return response.content[0].text
        except Exception as e:
            logger.error(f"LLM Q&A failed: {e}")
            return f"Error generating response: {str(e)}"

    def compare_players(self, player1_profile: dict, player2_profile: dict) -> str:
        """Generate a head-to-head player comparison narrative."""
        if not self._is_available():
            return "LLM not available."

        prompt = f"""Compare these two players as a scout would:

PLAYER 1: {player1_profile.get('player')} ({player1_profile.get('team')})
Score: {player1_profile.get('overall_score')}/100
Percentiles: {json.dumps(player1_profile.get('percentiles', {}), indent=2)}

PLAYER 2: {player2_profile.get('player')} ({player2_profile.get('team')})
Score: {player2_profile.get('overall_score')}/100
Percentiles: {json.dumps(player2_profile.get('percentiles', {}), indent=2)}

Write a 200-word head-to-head scout comparison covering:
1. Who excels in attack vs defense
2. Which is better suited for a high-pressing system vs possession play
3. Which player you'd recommend and why
Be specific with numbers from the data."""

        try:
            response = self.client.messages.create(
                model=self.MODEL,
                max_tokens=400,
                messages=[{"role": "user", "content": prompt}]
            )
            return response.content[0].text
        except Exception as e:
            return f"Comparison failed: {str(e)}"

    def _format_metrics(self, profile: dict, comparison: dict) -> str:
        """Format percentile metrics for the prompt."""
        lines = []
        for metric, percentile in profile.get("percentiles", {}).items():
            comp_data = comparison.get(metric, {})
            player_val = comp_data.get("player_value", "N/A")
            lines.append(f"  {metric}: {percentile:.0f}th percentile (value: {player_val})")
        return "\n".join(lines)

    def _format_similar(self, similar_players: list) -> str:
        """Format similar players for the prompt."""
        if not similar_players:
            return "No comparable players found in dataset."
        lines = []
        for sp in similar_players[:3]:
            lines.append(f"  - {sp['player']} ({sp['team']}): {sp['similarity_score']:.0f}% similar")
        return "\n".join(lines)

    def _format_comparison(self, comparison: dict) -> str:
        """Format position group comparison."""
        lines = []
        for metric, data in list(comparison.items())[:4]:
            z = data.get("z_score", 0)
            direction = "above" if z > 0 else "below"
            lines.append(f"  {metric}: {abs(z):.1f} std devs {direction} position average")
        return "\n".join(lines)

    def _fallback_report(self, profile: dict, similar_players: list) -> str:
        """Generate a basic report without LLM (fallback)."""
        player = profile.get("player", "Unknown")
        team = profile.get("team", "Unknown")
        score = profile.get("overall_score", 0)
        position = profile.get("position_group", "Unknown")

        similars = ", ".join([sp["player"] for sp in similar_players[:3]]) if similar_players else "N/A"

        return f"""## Scouting Report: {player}

**Executive Summary**
{player} ({team}) is a {position} with an overall scouting score of {score}/100.

**Technical Profile**
Based on available metrics, the player has been evaluated across key performance indicators
for their position group. The radar profile shows relative strengths and weaknesses
compared to peers in the same position.

**Similar Players**
Style-comparable players in the dataset: {similars}

**Note**
For detailed AI-powered analysis, please configure your ANTHROPIC_API_KEY in the .env file.
"""
