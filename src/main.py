"""
Synthetic Learner Agent — Entry Point

Run an evaluation:
  python -m src.main

This sets up a persona, defines what to test, and lets the agent loose.
"""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .types import EvaluationConfig, TestObjective
from .personas import get_persona
from .tutor_client import DEFAULT_TUTOR_PROMPT
from .agent import run_evaluation
from .results import save_results

console = Console()


def print_report(report):
    """Pretty-print the evaluation report."""

    console.print("\n")
    console.print(Panel(
        f"[bold]{report.overall_summary}[/bold]",
        title="📊 Evaluation Report",
        border_style="blue",
        padding=(1, 2),
    ))

    # Scores table
    table = Table(title="Objective Scores", show_lines=True)
    table.add_column("Objective", style="bold")
    table.add_column("Score", justify="center")
    table.add_column("Summary", max_width=60)

    for score in report.scores:
        # Color-code the score
        score_val = score.score
        if score_val >= 4:
            color = "green"
        elif score_val >= 3:
            color = "yellow"
        else:
            color = "red"

        table.add_row(
            score.objective.value.replace("_", " ").title(),
            f"[{color}]{score_val}/5[/{color}]",
            score.summary[:200],
        )

    console.print(table)

    # Recommendations
    if report.recommendations:
        console.print("\n[bold]Recommendations:[/bold]")
        for i, rec in enumerate(report.recommendations, 1):
            console.print(f"  {i}. {rec}")

    # Conversation log
    console.print(f"\n[dim]Total turns: {report.total_turns} | "
                  f"Stopped: {report.stopped_reason}[/dim]")

    console.print("\n[bold]Full Conversation:[/bold]")
    for msg in report.conversation:
        role_color = "cyan" if msg.role == "learner" else "green"
        console.print(f"  [{role_color}]{msg.role.upper()}:[/{role_color}] {msg.content}")
        console.print()


def main():
    """Run a default evaluation to demonstrate the agent."""

    console.print(Panel(
        "[bold]Synthetic Learner Agent[/bold]\n"
        "Autonomous AI tutor evaluation system\n\n"
        "This agent will roleplay as a synthetic learner, interact with\n"
        "an AI tutor, and produce a structured evaluation report.",
        border_style="blue",
    ))

    # --- Configure the evaluation ---

    # Pick a persona
    persona = get_persona("Marcus")  # Confident but Wrong

    # Define what to test
    objectives = [
        TestObjective.MISCONCEPTION_DETECTION,
        TestObjective.SCAFFOLDING_QUALITY,
        TestObjective.SOCRATIC_METHOD,
    ]

    # Build the evaluation config
    config = EvaluationConfig(
        persona=persona,
        objectives=objectives,
        max_turns=8,
        target_tutor_prompt=DEFAULT_TUTOR_PROMPT,
    )

    # --- Run the agent ---
    console.print("\n[bold]Running evaluation...[/bold]\n")
    report = run_evaluation(config)

    # --- Print results ---
    print_report(report)

    # --- Save results ---
    json_path = save_results(report)
    console.print(f"\n[dim]Results saved to {json_path.parent}/[/dim]")


if __name__ == "__main__":
    main()
