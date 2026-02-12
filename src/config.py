"""
Configuration for the Synthetic Learner Agent.
Loads environment variables and sets up the Anthropic client.
"""

import os
from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()

# ---------------------------------------------------------------------------
# API Setup
# ---------------------------------------------------------------------------

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

AGENT_MODEL = os.getenv("AGENT_MODEL", "claude-sonnet-4-5-20250929")
TUTOR_MODEL = os.getenv("TUTOR_MODEL", "claude-sonnet-4-5-20250929")

# ---------------------------------------------------------------------------
# Agent Defaults
# ---------------------------------------------------------------------------

MAX_TURNS = 12           # Default max conversation turns
MAX_RETRIES = 2          # Retries on API errors
