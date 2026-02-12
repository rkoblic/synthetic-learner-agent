"""
Results storage and listing for the Synthetic Learner Agent.

Save evaluation results:
    from .results import save_results
    save_results(report)

List past evaluations:
    python -m src.results
"""

import json
from dataclasses import fields
from datetime import datetime
from enum import Enum
from pathlib import Path

from .types import EvaluationReport

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


def _serialize(obj):
    """Convert dataclasses and enums to JSON-serializable primitives."""
    if isinstance(obj, Enum):
        return obj.value
    if hasattr(obj, "__dataclass_fields__"):
        return {f.name: _serialize(getattr(obj, f.name)) for f in fields(obj)}
    if isinstance(obj, list):
        return [_serialize(item) for item in obj]
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    return obj


def report_to_dict(report: EvaluationReport) -> dict:
    """Convert an EvaluationReport to a JSON-serializable dict."""
    data = _serialize(report)
    data["_meta"] = {
        "saved_at": datetime.now().isoformat(),
        "version": 1,
    }
    return data


def _compute_avg_score(report: EvaluationReport) -> float:
    """Average of all objective scores, or 0.0 if none."""
    if not report.scores:
        return 0.0
    return round(sum(s.score for s in report.scores) / len(report.scores), 1)


def _build_filename_stem(report: EvaluationReport, timestamp: datetime) -> str:
    """Build the base filename (no extension) for result files."""
    # Extract just the persona name (before the em-dash separator)
    persona_name = report.persona_used.split("—")[0].strip()
    safe_name = persona_name.lower().replace(" ", "_")

    ts = timestamp.strftime("%Y%m%d_%H%M%S")
    avg = _compute_avg_score(report)

    return f"{safe_name}_{ts}_{avg}"


def _format_markdown(report: EvaluationReport, timestamp: datetime) -> str:
    """Format the report as a human-readable Markdown file."""
    avg = _compute_avg_score(report)
    persona_name = report.persona_used.split("—")[0].strip()

    lines = [
        f"# Evaluation Report: {persona_name}",
        f"**Date:** {timestamp.strftime('%Y-%m-%d %H:%M:%S')}  ",
        f"**Persona:** {report.persona_used}  ",
        f"**Total turns:** {report.total_turns}  ",
        f"**Stopped:** {report.stopped_reason}  ",
        f"**Average score:** {avg} / 5",
        "",
        "## Overall Summary",
        report.overall_summary,
        "",
    ]

    # Scores summary table
    lines.append("## Scores")
    lines.append("")
    lines.append("| Objective | Score | Summary |")
    lines.append("|-----------|-------|---------|")
    for s in report.scores:
        obj_name = s.objective.value.replace("_", " ").title()
        short = s.summary[:80] + "..." if len(s.summary) > 80 else s.summary
        lines.append(f"| {obj_name} | {s.score}/5 | {short} |")
    lines.append("")

    # Detailed score sections
    for s in report.scores:
        obj_name = s.objective.value.replace("_", " ").title()
        lines.append(f"### {obj_name} ({s.score}/5)")
        lines.append(s.summary)
        lines.append("")
        if s.evidence:
            lines.append("**Evidence:**")
            for e in s.evidence:
                lines.append(f"- {e}")
            lines.append("")

    # Recommendations
    if report.recommendations:
        lines.append("## Recommendations")
        for i, rec in enumerate(report.recommendations, 1):
            lines.append(f"{i}. {rec}")
        lines.append("")

    # Turn observations table
    if report.turn_observations:
        lines.append("## Turn Observations")
        lines.append("")
        lines.append("| Turn | Scaffolding | Misconception | Probing Q | Direct Answer | Emotion | Notes |")
        lines.append("|------|-------------|---------------|-----------|---------------|---------|-------|")
        for obs in report.turn_observations:
            yn = lambda b: "Yes" if b else "No"
            short_notes = obs.notes[:60] + "..." if len(obs.notes) > 60 else obs.notes
            lines.append(
                f"| {obs.turn_number} "
                f"| {yn(obs.detected_scaffolding)} "
                f"| {yn(obs.detected_misconception_response)} "
                f"| {yn(obs.asked_probing_question)} "
                f"| {yn(obs.gave_direct_answer)} "
                f"| {yn(obs.acknowledged_emotion)} "
                f"| {short_notes} |"
            )
        lines.append("")

    return "\n".join(lines)


def _format_conversation_log(report: EvaluationReport) -> str:
    """Format the conversation as a plain-text log."""
    lines = [
        "Evaluation Conversation Log",
        f"Persona: {report.persona_used}",
        "=" * 40,
        "",
    ]

    for msg in report.conversation:
        role_label = msg.role.upper()
        lines.append(f"[Turn {msg.turn_number}] {role_label}:")
        lines.append(msg.content)
        lines.append("")

    lines.append("=" * 40)
    lines.append(f"Total turns: {report.total_turns}")
    lines.append(f"Stopped: {report.stopped_reason}")

    return "\n".join(lines)


def save_results(report: EvaluationReport) -> Path:
    """
    Save evaluation results to the results/ directory.

    Creates three files:
      - {stem}.json              — canonical full report
      - {stem}.md                — human-readable summary
      - {stem}_conversation.txt  — raw conversation log

    Returns the path to the JSON file.
    """
    RESULTS_DIR.mkdir(exist_ok=True)

    timestamp = datetime.now()
    stem = _build_filename_stem(report, timestamp)

    # JSON — canonical format
    json_path = RESULTS_DIR / f"{stem}.json"
    data = report_to_dict(report)
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False))

    # Markdown — human-readable summary
    md_path = RESULTS_DIR / f"{stem}.md"
    md_path.write_text(_format_markdown(report, timestamp))

    # Conversation log — plain text
    convo_path = RESULTS_DIR / f"{stem}_conversation.txt"
    convo_path.write_text(_format_conversation_log(report))

    return json_path


def load_results() -> list[dict]:
    """Load all saved evaluation results, newest first."""
    if not RESULTS_DIR.exists():
        return []

    results = []
    for path in RESULTS_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text())
            data["_filepath"] = str(path)
            results.append(data)
        except (json.JSONDecodeError, OSError):
            continue

    results.sort(
        key=lambda d: d.get("_meta", {}).get("saved_at", ""),
        reverse=True,
    )
    return results


def list_results():
    """Print a table of all saved evaluation results."""
    from rich.console import Console
    from rich.table import Table

    console = Console()
    results = load_results()

    if not results:
        console.print("[dim]No evaluation results found. Run an evaluation first.[/dim]")
        console.print("[dim]  python -m src.main[/dim]")
        return

    table = Table(title="Evaluation Results", show_lines=True)
    table.add_column("#", style="dim", justify="right")
    table.add_column("Persona", style="bold")
    table.add_column("Date", style="cyan")
    table.add_column("Turns", justify="center")
    table.add_column("Avg Score", justify="center")
    table.add_column("Objectives", max_width=40)
    table.add_column("Stopped", style="dim")

    for i, result in enumerate(results, 1):
        scores = result.get("scores", [])
        if scores:
            avg = round(sum(s["score"] for s in scores) / len(scores), 1)
        else:
            avg = 0.0

        if avg >= 4.0:
            score_str = f"[green]{avg}/5[/green]"
        elif avg >= 3.0:
            score_str = f"[yellow]{avg}/5[/yellow]"
        else:
            score_str = f"[red]{avg}/5[/red]"

        objectives = result.get("objectives_tested", [])
        obj_str = ", ".join(
            o.replace("_", " ").title() if isinstance(o, str) else str(o)
            for o in objectives
        )

        saved_at = result.get("_meta", {}).get("saved_at", "unknown")
        if saved_at != "unknown":
            try:
                dt = datetime.fromisoformat(saved_at)
                date_str = dt.strftime("%Y-%m-%d %H:%M")
            except ValueError:
                date_str = saved_at
        else:
            date_str = "unknown"

        persona = result.get("persona_used", "unknown")
        persona_short = persona.split("—")[0].strip()

        table.add_row(
            str(i),
            persona_short,
            date_str,
            str(result.get("total_turns", "?")),
            score_str,
            obj_str,
            result.get("stopped_reason", "?"),
        )

    console.print(table)
    console.print(f"\n[dim]Results directory: {RESULTS_DIR}[/dim]")


if __name__ == "__main__":
    list_results()
