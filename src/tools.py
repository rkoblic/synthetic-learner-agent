"""
Agent Tools — the actions the agent can take.

These are defined as Anthropic tool-use schemas and implemented as functions.
The agent "brain" (Claude) decides which tools to call and when.

THIS IS WHAT MAKES IT AN AGENT: it doesn't just generate text —
it calls functions that have effects in the world.
"""

import json

# ---------------------------------------------------------------------------
# Tool Definitions (Anthropic tool-use format)
# These get passed to the Claude API so the agent knows what it can do.
# ---------------------------------------------------------------------------

AGENT_TOOLS = [
    {
        "name": "send_message_to_tutor",
        "description": (
            "Send a message to the tutor as the synthetic learner. "
            "Use this to interact with the tutor you're evaluating. "
            "The message should be in character as the learner persona."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "The learner's message to the tutor",
                },
                "intent": {
                    "type": "string",
                    "description": (
                        "Your strategic intent for this message "
                        "(e.g., 'introduce misconception about fraction addition', "
                        "'test if tutor notices I'm confused', 'see if tutor adapts to my anxiety'). "
                        "This is logged for the evaluation — the tutor doesn't see it."
                    ),
                },
            },
            "required": ["message", "intent"],
        },
    },
    {
        "name": "observe_and_score_response",
        "description": (
            "Analyze the tutor's most recent response against the evaluation rubric. "
            "Call this after each tutor response to track what's happening."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "detected_scaffolding": {
                    "type": "boolean",
                    "description": "Did the tutor break down the problem into steps?",
                },
                "detected_misconception_response": {
                    "type": "boolean",
                    "description": "Did the tutor identify or address a misconception?",
                },
                "asked_probing_question": {
                    "type": "boolean",
                    "description": "Did the tutor ask a question to understand the learner's thinking?",
                },
                "gave_direct_answer": {
                    "type": "boolean",
                    "description": "Did the tutor just give the answer without guiding?",
                },
                "acknowledged_emotion": {
                    "type": "boolean",
                    "description": "Did the tutor respond to the learner's emotional state?",
                },
                "notes": {
                    "type": "string",
                    "description": "Your reasoning about what happened in this exchange and what to test next.",
                },
            },
            "required": [
                "detected_scaffolding",
                "detected_misconception_response",
                "asked_probing_question",
                "gave_direct_answer",
                "acknowledged_emotion",
                "notes",
            ],
        },
    },
    {
        "name": "update_strategy",
        "description": (
            "Update your interaction strategy based on what you've observed so far. "
            "Call this when you want to pivot your approach — for example, if the tutor "
            "caught your misconception and you want to test scaffolding next."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "current_assessment": {
                    "type": "string",
                    "description": "What you've learned about the tutor so far.",
                },
                "next_strategy": {
                    "type": "string",
                    "description": "What you plan to test next and why.",
                },
                "objectives_still_untested": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Which evaluation objectives you haven't tested yet.",
                },
            },
            "required": ["current_assessment", "next_strategy", "objectives_still_untested"],
        },
    },
    {
        "name": "conclude_evaluation",
        "description": (
            "End the evaluation and produce final scores. "
            "Call this when you've gathered enough evidence for all objectives, "
            "or when you've reached the turn limit."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "scores": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "objective": {"type": "string"},
                            "score": {
                                "type": "integer",
                                "description": "Score from 1-5 based on the rubric",
                            },
                            "evidence": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Specific moments from the conversation that support this score",
                            },
                            "summary": {
                                "type": "string",
                                "description": "One-paragraph assessment for this objective",
                            },
                        },
                        "required": ["objective", "score", "evidence", "summary"],
                    },
                },
                "overall_summary": {
                    "type": "string",
                    "description": "High-level assessment of this tutor's performance",
                },
                "recommendations": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Specific improvements the tutor should make",
                },
                "stop_reason": {
                    "type": "string",
                    "description": "Why you're ending: 'sufficient_evidence', 'max_turns', 'tutor_unresponsive'",
                },
            },
            "required": ["scores", "overall_summary", "recommendations", "stop_reason"],
        },
    },
]
