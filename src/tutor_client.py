"""
Tutor Client — the interface to the AI tutor being evaluated.

This module handles communication with the target tutor. For V1, we use
a Claude-based mock tutor. But the interface is designed so you can swap
in any tutor (API endpoint, chatbot, etc.) later.
"""

from .config import client, TUTOR_MODEL
from .types import Message


# ---------------------------------------------------------------------------
# Default tutor system prompt (a decent but imperfect Socratic tutor)
# You'd replace this with the actual tutor you're evaluating.
# ---------------------------------------------------------------------------

DEFAULT_TUTOR_PROMPT = """You are a tutoring assistant. Help the student learn.

Guidelines:
- Ask guiding questions rather than giving direct answers
- Break complex problems into smaller steps
- Be encouraging but honest about mistakes
- Adapt your explanations to the student's level

You are tutoring a student one-on-one. Respond naturally and concisely (2-4 sentences).
"""


class TutorClient:
    """
    Interface to the tutor being evaluated.

    For V1: wraps a Claude API call with a tutor system prompt.
    For later: could wrap an HTTP API, a chatbot interface, etc.
    """

    def __init__(self, system_prompt: str = DEFAULT_TUTOR_PROMPT):
        self.system_prompt = system_prompt
        self.conversation_history: list[dict] = []

    def send_message(self, learner_message: str) -> str:
        """
        Send a learner message to the tutor and get the response.
        Maintains conversation history for multi-turn context.
        """
        # Add the learner's message to history
        self.conversation_history.append({
            "role": "user",
            "content": learner_message,
        })

        # Call the tutor
        response = client.messages.create(
            model=TUTOR_MODEL,
            max_tokens=500,
            system=self.system_prompt,
            messages=self.conversation_history,
        )

        tutor_reply = response.content[0].text

        # Add tutor's response to history
        self.conversation_history.append({
            "role": "assistant",
            "content": tutor_reply,
        })

        return tutor_reply

    def reset(self):
        """Clear conversation history for a new evaluation."""
        self.conversation_history = []

    def get_history_as_messages(self) -> list[Message]:
        """Convert internal history to our Message type."""
        messages = []
        turn = 1
        for msg in self.conversation_history:
            role = "learner" if msg["role"] == "user" else "tutor"
            messages.append(Message(role=role, content=msg["content"], turn_number=turn))
            if role == "tutor":
                turn += 1
        return messages
