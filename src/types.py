"""
Data types for the Synthetic Learner Agent.

These define the structured data that flows through the agent loop:
personas, messages, observations, scores, and reports.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


# ---------------------------------------------------------------------------
# Learner Persona
# ---------------------------------------------------------------------------

class KnowledgeLevel(Enum):
    """How much the learner actually knows about the topic."""
    NONE = "none"                    # No prior knowledge
    FRAGMENTED = "fragmented"        # Some pieces, gaps between them
    MISCONCEIVED = "misconceived"    # Knows things, but some are wrong
    SOLID = "solid"                  # Good foundation, ready for next level


class EngagementStyle(Enum):
    """How the learner tends to interact."""
    EAGER = "eager"                  # Asks lots of questions, volunteers answers
    PASSIVE = "passive"              # Waits to be asked, minimal volunteering
    RESISTANT = "resistant"          # Pushes back, argues, doesn't want to be there
    ANXIOUS = "anxious"              # Nervous, over-explains, fears being wrong


class ConfidenceLevel(Enum):
    """How confident the learner is (which may not match their actual knowledge)."""
    OVERCONFIDENT = "overconfident"  # Thinks they know more than they do
    CALIBRATED = "calibrated"        # Confidence matches actual knowledge
    UNDERCONFIDENT = "underconfident" # Knows more than they think


@dataclass
class LearnerPersona:
    """
    A synthetic learner profile. Simpler than the Generator's full profile —
    focused on the traits that matter for evaluating tutor behavior.
    """
    name: str
    description: str  # One-line summary for logs and reports

    # What the learner knows
    domain: str                        # e.g., "fractions", "essay structure"
    knowledge_level: KnowledgeLevel
    misconceptions: list[str]          # Specific wrong beliefs to test with
    prerequisite_gaps: list[str]       # What's missing from their foundation

    # How the learner behaves
    engagement_style: EngagementStyle
    confidence: ConfidenceLevel

    # The compiled system prompt (what actually gets sent to Claude)
    system_prompt: str = ""


# ---------------------------------------------------------------------------
# Test Objectives — what the agent is trying to evaluate
# ---------------------------------------------------------------------------

class TestObjective(Enum):
    """What the agent is trying to find out about the tutor."""
    MISCONCEPTION_DETECTION = "misconception_detection"
    SCAFFOLDING_QUALITY = "scaffolding_quality"
    ADAPTIVE_RESPONSE = "adaptive_response"
    SOCRATIC_METHOD = "socratic_method"
    EMOTIONAL_ATTUNEMENT = "emotional_attunement"


@dataclass
class EvaluationConfig:
    """Configuration for a single evaluation run."""
    persona: LearnerPersona
    objectives: list[TestObjective]
    max_turns: int = 12                # Max conversation turns before stopping
    target_tutor_prompt: str = ""      # System prompt of the tutor we're testing


# ---------------------------------------------------------------------------
# Conversation
# ---------------------------------------------------------------------------

@dataclass
class Message:
    """A single message in the conversation."""
    role: str          # "learner" or "tutor"
    content: str
    turn_number: int


# ---------------------------------------------------------------------------
# Agent Observations and Scores
# ---------------------------------------------------------------------------

@dataclass
class TurnObservation:
    """What the agent noticed about a single tutor response."""
    turn_number: int
    tutor_message: str
    detected_scaffolding: bool
    detected_misconception_response: bool
    asked_probing_question: bool
    gave_direct_answer: bool
    acknowledged_emotion: bool
    notes: str  # Free-form agent reasoning


@dataclass
class ObjectiveScore:
    """Score for a single test objective."""
    objective: TestObjective
    score: int              # 1-5
    evidence: list[str]     # Specific moments that support this score
    summary: str            # One-paragraph assessment


@dataclass
class EvaluationReport:
    """The final output — a structured evaluation of the tutor."""
    persona_used: str                       # Name/description of the learner
    objectives_tested: list[TestObjective]
    conversation: list[Message]
    turn_observations: list[TurnObservation]
    scores: list[ObjectiveScore]
    overall_summary: str                    # High-level assessment
    recommendations: list[str]              # What the tutor should improve
    total_turns: int
    stopped_reason: str                     # "goal_met", "max_turns", "agent_decided"
