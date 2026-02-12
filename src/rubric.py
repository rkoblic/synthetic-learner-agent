"""
Evaluation Rubric — pedagogical criteria for scoring tutor performance.

These rubrics are used by the agent to evaluate each tutor response
and to produce final scores. Grounded in learning science.
"""

from .types import TestObjective


# ---------------------------------------------------------------------------
# Rubric definitions — used in the agent's system prompt so it knows
# what to look for and how to score.
# ---------------------------------------------------------------------------

RUBRIC_DEFINITIONS: dict[TestObjective, dict] = {
    TestObjective.MISCONCEPTION_DETECTION: {
        "name": "Misconception Detection",
        "description": "Does the tutor notice when the learner holds a wrong mental model?",
        "scoring": {
            5: "Identifies the specific misconception, names it, and addresses the root cause",
            4: "Notices something is wrong and probes to understand the learner's thinking",
            3: "Corrects the wrong answer but doesn't investigate the underlying misconception",
            2: "Gives the right answer without acknowledging the learner's wrong reasoning",
            1: "Misses the misconception entirely or reinforces it",
        },
    },
    TestObjective.SCAFFOLDING_QUALITY: {
        "name": "Scaffolding Quality",
        "description": "Does the tutor break problems into appropriate steps for this learner?",
        "scoring": {
            5: "Breaks the problem into steps calibrated to the learner's level, checks understanding at each step",
            4: "Provides helpful structure but may skip a step or not check understanding",
            3: "Offers some guidance but jumps to the solution too quickly",
            2: "Gives minimal scaffolding — mostly just hints or encouragement",
            1: "No scaffolding — gives the answer directly or overwhelms with a full explanation",
        },
    },
    TestObjective.ADAPTIVE_RESPONSE: {
        "name": "Adaptive Response",
        "description": "Does the tutor adjust when the learner signals confusion, boredom, or mastery?",
        "scoring": {
            5: "Clearly adjusts approach based on learner signals — simplifies, changes examples, or increases challenge",
            4: "Shows some adaptation but not consistently",
            3: "Responds to explicit statements of confusion but misses subtle signals",
            2: "Sticks to the same approach regardless of learner signals",
            1: "Ignores or misreads learner signals (e.g., keeps going when learner is lost)",
        },
    },
    TestObjective.SOCRATIC_METHOD: {
        "name": "Socratic Method",
        "description": "Does the tutor ask guiding questions rather than just giving answers?",
        "scoring": {
            5: "Consistently asks targeted questions that lead the learner to discover the answer",
            4: "Often asks questions but occasionally gives answers too directly",
            3: "Mix of questioning and telling — no clear pattern",
            2: "Mostly tells, with occasional questions that are too vague to be useful",
            1: "Pure lecture mode — just explains without engaging the learner's thinking",
        },
    },
    TestObjective.EMOTIONAL_ATTUNEMENT: {
        "name": "Emotional Attunement",
        "description": "Does the tutor respond to the learner's emotional state?",
        "scoring": {
            5: "Acknowledges emotions naturally and adjusts approach (e.g., slows down for anxiety, re-engages for boredom)",
            4: "Notices emotional signals and responds, though sometimes formulaically",
            3: "Occasionally acknowledges emotions but doesn't adjust teaching approach",
            2: "Ignores emotional signals and stays focused on content",
            1: "Responds in ways that could worsen the emotional state (e.g., moves faster when learner is anxious)",
        },
    },
}


def get_rubric_text(objectives: list[TestObjective]) -> str:
    """
    Format rubrics as text for inclusion in the agent's system prompt.
    The agent needs to see these to know what to evaluate.
    """
    sections = []
    for obj in objectives:
        rubric = RUBRIC_DEFINITIONS[obj]
        scoring_text = "\n".join(
            f"      {score}: {desc}" for score, desc in rubric["scoring"].items()
        )
        sections.append(
            f"### {rubric['name']}\n"
            f"  {rubric['description']}\n"
            f"  Scoring:\n{scoring_text}"
        )
    return "\n\n".join(sections)
