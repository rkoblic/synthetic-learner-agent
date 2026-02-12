"""
SSE event types for streaming evaluation progress.

These event names match what the frontend will listen for via EventSource.
The callback signature is: (event_type: str, data: dict) -> None
"""

from typing import Callable, Optional

# Type alias for the event callback
EventCallback = Optional[Callable[[str, dict], None]]

# Event type constants
EVAL_STARTED = "eval_started"
AGENT_THINKING = "agent_thinking"
LEARNER_MESSAGE = "learner_message"
TUTOR_RESPONSE = "tutor_response"
OBSERVATION = "observation"
STRATEGY_UPDATE = "strategy_update"
EVAL_COMPLETE = "eval_complete"
MAX_TURNS_REACHED = "max_turns_reached"
ERROR = "error"
