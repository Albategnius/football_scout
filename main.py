"""
Football Player Scouting Platform
Main entry point
"""

import os
from dotenv import load_dotenv

load_dotenv()

from app.routes import app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    debug = os.environ.get("FLASK_DEBUG", "True").lower() == "true"

    print("=" * 60)
    print("  ⚽  Football Scout AI Platform")
    print("=" * 60)
    print(f"  → Server:  http://localhost:{port}")
    print(f"  → Debug:   {debug}")
    print(f"  → LLM:     {'✓ Configured' if os.environ.get('ANTHROPIC_API_KEY') else '✗ No API key (set ANTHROPIC_API_KEY)'}")
    print("=" * 60)

    app.run(host="0.0.0.0", port=port, debug=debug)
