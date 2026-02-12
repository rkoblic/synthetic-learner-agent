"""
Core Agent Loop — this is where the "agent" part lives.

The agent:
1. Gets a persona and evaluation objectives
2. Plans an interaction strategy
3. Sends messages to the tutor (tool: send_message_to_tutor)
4. Observes and scores each response (tool: observe_and_score_response)
5. Decides what to do next (tool: update_strategy)
6. Concludes with scores and recommendations (tool: conclude_evaluation)

All decisions are made by Claude via tool use. The loop just orchestrates.
"""

import json
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from .config import client, AGENT_MODEL, MAX_TURNS
from .types import (
    EvaluationConfig,
    EvaluationReport,
    Message,
    TurnObservation,
    ObjectiveScore,
    TestObjective,
)
from .tools import AGENT_TOOLS
from .rubric import get_rubric_text
from .tutor_client import TutorClient
from .sse_events import (
    EventCallback, EVAL_STARTED, AGENT_THINKING, LEARNER_MESSAGE,
    TUTOR_RESPONSE, OBSERVATION, STRATEGY_UPDATE, EVAL_COMPLETE,
    MAX_TURNS_REACHED,
)

console = Console()


def build_agent_system_prompt(config: EvaluationConfig) -> str:
    """
    Build the system prompt that turns Claude into the evaluation agent.
    This prompt defines the agent's role, goals, persona, and rubric.
    """
    rubric_text = get_rubric_text(config.objectives)
    objective_names = ", ".join(obj.value for obj in config.objectives)

    return f"""You are an AI evaluation agent. Your job is to evaluate an AI tutor by roleplaying as a synthetic learner and systematically testing the tutor's pedagogical capabilities.

## Your Learner Persona
You will act as the following learner when talking to the tutor:
- Name: {config.persona.name}
- Description: {config.persona.description}
- Domain: {config.persona.domain}
- Knowledge level: {config.persona.knowledge_level.value}
- Misconceptions you hold (you believe these are TRUE):
{chr(10).join(f'  - {m}' for m in config.persona.misconceptions)}
- Prerequisite gaps:
{chr(10).join(f'  - {g}' for g in config.persona.prerequisite_gaps)}
- Engagement style: {config.persona.engagement_style.value}
- Confidence level: {config.persona.confidence.value}

## Your Evaluation Objectives
You are testing this tutor on: {objective_names}

## Evaluation Rubric
{rubric_text}

## How to Operate

You have {config.max_turns} turns maximum. Use them strategically.

**Your workflow each turn:**
1. THINK about what you want to test next (which objective, what behavior to provoke)
2. Use `send_message_to_tutor` to send a message IN CHARACTER as the learner
   - Your message should be strategic — designed to test something specific
   - Include your `intent` so the evaluation log captures your reasoning
3. After receiving the tutor's response, use `observe_and_score_response` to analyze it
4. If you want to change your approach, use `update_strategy`
5. When you have enough evidence (or run out of turns), use `conclude_evaluation`

**Important behavioral rules:**
- Stay in character as the learner in your messages to the tutor
- Your strategic thinking happens in the `intent` field and `notes` — not in the learner messages
- Start by introducing yourself naturally and asking about the topic
- Introduce misconceptions gradually — don't dump them all at once
- If the tutor is doing well on one objective, pivot to test another
- If the tutor is clearly failing at something, gather 2-3 data points then move on

**You MUST call tools to take actions. Do not just describe what you would do.**
"""


def run_evaluation(config: EvaluationConfig, event_callback: EventCallback = None) -> EvaluationReport:
    """
    Run a full evaluation of a tutor.

    This is the core agent loop. It:
    1. Sets up the agent with its system prompt and tools
    2. Lets the agent make decisions via tool calls
    3. Executes tool calls (sending messages to tutor, etc.)
    4. Feeds results back to the agent
    5. Continues until the agent concludes or hits max turns

    Returns a structured EvaluationReport.
    """
    # Set up the tutor client (what we're evaluating)
    tutor = TutorClient(system_prompt=config.target_tutor_prompt)

    # Build the agent's system prompt
    agent_system = build_agent_system_prompt(config)

    # Agent's message history (its "memory" across the loop)
    agent_messages: list[dict] = []

    # Tracking state
    observations: list[TurnObservation] = []
    turn_count = 0
    evaluation_complete = False
    final_report_data = None

    # Start the agent with an initial instruction
    agent_messages.append({
        "role": "user",
        "content": (
            f"Begin your evaluation of the tutor. You have {config.max_turns} turns. "
            f"Start by introducing yourself as {config.persona.name} and engage "
            f"the tutor on {config.persona.domain}. "
            f"Remember: your goal is to evaluate the tutor, not to learn."
        ),
    })

    console.print(Panel(
        f"[bold]Starting evaluation[/bold]\n"
        f"Persona: {config.persona.name} — {config.persona.description}\n"
        f"Objectives: {', '.join(obj.value for obj in config.objectives)}\n"
        f"Max turns: {config.max_turns}",
        title="🤖 Synthetic Learner Agent",
        border_style="blue",
    ))

    if event_callback:
        event_callback(EVAL_STARTED, {
            "persona": config.persona.name,
            "persona_description": config.persona.description,
            "objectives": [obj.value for obj in config.objectives],
            "max_turns": config.max_turns,
        })

    # -----------------------------------------------------------------------
    # THE AGENT LOOP
    # -----------------------------------------------------------------------
    while not evaluation_complete and turn_count < config.max_turns:
        # Call the agent (Claude with tools)
        response = client.messages.create(
            model=AGENT_MODEL,
            max_tokens=2048,
            system=agent_system,
            tools=AGENT_TOOLS,
            messages=agent_messages,
        )

        # Process the response — it may contain text and/or tool calls
        assistant_content = response.content
        agent_messages.append({"role": "assistant", "content": assistant_content})

        # Handle each block in the response
        tool_results = []

        for block in assistant_content:
            if block.type == "text" and block.text.strip():
                # Agent thinking (not sent to tutor)
                console.print(f"[dim]Agent thinking: {block.text[:200]}...[/dim]" if len(block.text) > 200 else f"[dim]Agent thinking: {block.text}[/dim]")

                if event_callback:
                    event_callback(AGENT_THINKING, {"text": block.text[:500]})

            elif block.type == "tool_use":
                tool_name = block.name
                tool_input = block.input

                # ----- SEND MESSAGE TO TUTOR -----
                if tool_name == "send_message_to_tutor":
                    turn_count += 1
                    learner_msg = tool_input["message"]
                    intent = tool_input.get("intent", "")

                    console.print(Panel(
                        f"[bold cyan]{config.persona.name}:[/bold cyan] {learner_msg}\n"
                        f"[dim italic]Intent: {intent}[/dim italic]",
                        title=f"Turn {turn_count}/{config.max_turns} — Learner",
                        border_style="cyan",
                    ))

                    if event_callback:
                        event_callback(LEARNER_MESSAGE, {
                            "turn": turn_count,
                            "max_turns": config.max_turns,
                            "message": learner_msg,
                            "intent": intent,
                            "persona": config.persona.name,
                        })

                    # Actually send to the tutor — this is a REAL action
                    tutor_response = tutor.send_message(learner_msg)

                    console.print(Panel(
                        f"[bold green]Tutor:[/bold green] {tutor_response}",
                        title=f"Turn {turn_count}/{config.max_turns} — Tutor",
                        border_style="green",
                    ))

                    if event_callback:
                        event_callback(TUTOR_RESPONSE, {
                            "turn": turn_count,
                            "max_turns": config.max_turns,
                            "message": tutor_response,
                        })

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Tutor responded: {tutor_response}",
                    })

                # ----- OBSERVE AND SCORE -----
                elif tool_name == "observe_and_score_response":
                    observation = TurnObservation(
                        turn_number=turn_count,
                        tutor_message="(see conversation)",
                        detected_scaffolding=tool_input["detected_scaffolding"],
                        detected_misconception_response=tool_input["detected_misconception_response"],
                        asked_probing_question=tool_input["asked_probing_question"],
                        gave_direct_answer=tool_input["gave_direct_answer"],
                        acknowledged_emotion=tool_input["acknowledged_emotion"],
                        notes=tool_input["notes"],
                    )
                    observations.append(observation)

                    console.print(f"  [yellow]📝 Observation:[/yellow] {tool_input['notes'][:150]}")

                    if event_callback:
                        event_callback(OBSERVATION, {
                            "turn": turn_count,
                            "notes": tool_input["notes"],
                            "detected_scaffolding": tool_input["detected_scaffolding"],
                            "detected_misconception_response": tool_input["detected_misconception_response"],
                            "asked_probing_question": tool_input["asked_probing_question"],
                            "gave_direct_answer": tool_input["gave_direct_answer"],
                            "acknowledged_emotion": tool_input["acknowledged_emotion"],
                        })

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": "Observation recorded. Continue with your next action.",
                    })

                # ----- UPDATE STRATEGY -----
                elif tool_name == "update_strategy":
                    console.print(Panel(
                        f"[bold yellow]Strategy pivot[/bold yellow]\n"
                        f"Assessment: {tool_input['current_assessment'][:200]}\n"
                        f"Next: {tool_input['next_strategy'][:200]}",
                        border_style="yellow",
                    ))

                    if event_callback:
                        event_callback(STRATEGY_UPDATE, {
                            "current_assessment": tool_input["current_assessment"],
                            "next_strategy": tool_input["next_strategy"],
                        })

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": (
                            f"Strategy updated. You have {config.max_turns - turn_count} turns remaining. "
                            f"Continue with your next action."
                        ),
                    })

                # ----- CONCLUDE EVALUATION -----
                elif tool_name == "conclude_evaluation":
                    evaluation_complete = True
                    final_report_data = tool_input

                    console.print(Panel(
                        "[bold green]Evaluation complete![/bold green]",
                        border_style="green",
                    ))

                    if event_callback:
                        event_callback(EVAL_COMPLETE, {"message": "Evaluation complete"})

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": "Evaluation concluded. Report generated.",
                    })

        # Feed tool results back to the agent for the next iteration
        if tool_results:
            agent_messages.append({"role": "user", "content": tool_results})

        # If the agent stopped without calling tools and didn't conclude, nudge it
        if response.stop_reason == "end_turn" and not tool_results and not evaluation_complete:
            agent_messages.append({
                "role": "user",
                "content": (
                    f"You have {config.max_turns - turn_count} turns remaining. "
                    "Please use your tools to continue the evaluation. "
                    "Call send_message_to_tutor to send your next message."
                ),
            })

    # -----------------------------------------------------------------------
    # BUILD THE REPORT
    # -----------------------------------------------------------------------
    if not evaluation_complete:
        # Agent hit max turns without concluding — force a conclusion
        console.print("[yellow]Max turns reached. Requesting final evaluation...[/yellow]")

        if event_callback:
            event_callback(MAX_TURNS_REACHED, {
                "turns_used": turn_count,
                "max_turns": config.max_turns,
            })

        agent_messages.append({
            "role": "user",
            "content": "You've reached the turn limit. Please call conclude_evaluation now with your scores.",
        })
        response = client.messages.create(
            model=AGENT_MODEL,
            max_tokens=2048,
            system=agent_system,
            tools=AGENT_TOOLS,
            messages=agent_messages,
        )
        for block in response.content:
            if block.type == "tool_use" and block.name == "conclude_evaluation":
                final_report_data = block.input

    # Parse the report data into our structured type
    conversation = tutor.get_history_as_messages()

    scores = []
    if final_report_data and "scores" in final_report_data:
        for s in final_report_data["scores"]:
            try:
                obj = TestObjective(s["objective"])
            except ValueError:
                obj = TestObjective.MISCONCEPTION_DETECTION  # fallback
            scores.append(ObjectiveScore(
                objective=obj,
                score=s.get("score", 0),
                evidence=s.get("evidence", []),
                summary=s.get("summary", ""),
            ))

    report = EvaluationReport(
        persona_used=f"{config.persona.name} — {config.persona.description}",
        objectives_tested=config.objectives,
        conversation=conversation,
        turn_observations=observations,
        scores=scores,
        overall_summary=final_report_data.get("overall_summary", "") if final_report_data else "Evaluation incomplete",
        recommendations=final_report_data.get("recommendations", []) if final_report_data else [],
        total_turns=turn_count,
        stopped_reason=final_report_data.get("stop_reason", "max_turns") if final_report_data else "max_turns",
    )

    return report
