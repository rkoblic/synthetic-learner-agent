# Synthetic Learner Agent

An AI agent that autonomously evaluates AI tutoring systems by simulating realistic learners.

## How This Differs from the Synthetic Learner Generator

The [Synthetic Learner Generator](https://github.com/your-repo/synthetic-learner-generator) is a **tool** — it generates learner personas and lets you chat with them or run scripted simulations.

This project is an **agent**. It:

- **Pursues goals**: "Test whether this tutor can detect and address misconceptions"
- **Makes decisions**: After each tutor response, the agent decides what to do next
- **Uses tools**: Calls functions to send messages, score responses, update strategy
- **Adapts**: Changes its approach based on what the tutor does
- **Produces evaluations**: The output isn't a conversation — it's a structured assessment

Think of it this way: the Generator creates the crash-test dummy. The Agent *drives it into the wall and writes the safety report*.

## Architecture

```
Agent Loop:
  1. CONFIGURE  → Build learner persona + load test objectives
  2. PLAN       → Choose interaction strategy for this evaluation
  3. ACT        → Send a message to the target tutor (tool call)
  4. OBSERVE    → Analyze the tutor's response (tool call)
  5. EVALUATE   → Score against pedagogical rubric (tool call)
  6. DECIDE     → Continue probing, pivot strategy, or conclude
  7. REPORT     → Generate structured evaluation (tool call)
```

The agent uses Claude's native tool-use (function calling) to take actions.
The "brain" is Claude with a system prompt that defines its role, goals, and available tools.
All decisions happen inside the agent loop — no human in the loop during evaluation.

**Two separate Claude instances**: The agent (learner) and the tutor are completely isolated. The tutor sees only plain text messages — it cannot see the agent's intent, observations, scores, persona, or strategy. This information wall ensures the tutor can't game the evaluation.

## Quick Start

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY

# Run an evaluation (CLI)
python -m src.main

# List past results
python -m src.results

# Start the API server
uvicorn src.server:app --reload
```

## API Server

FastAPI server with SSE streaming for the [frontend dashboard](https://github.com/rkoblic/synthetic-learner-dashboard).

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/evaluate` | Start evaluation, streams events via SSE |
| GET | `/results` | List all past evaluations |
| GET | `/results/{id}` | Get single evaluation with full report |
| GET | `/personas` | Available learner personas |
| GET | `/objectives` | Evaluation objectives with rubrics |

The SSE stream emits events as the evaluation runs: `eval_started`, `agent_thinking`, `learner_message`, `tutor_response`, `observation`, `strategy_update`, `eval_complete`/`max_turns_reached`, and `result`.

## Project Structure

```
src/
  main.py              # Entry point — configure and run an evaluation
  agent.py             # Core agent loop (perceive → reason → act)
  tools.py             # Tool definitions and implementations
  personas.py          # Learner persona definitions
  tutor_client.py      # Interface to target tutor (what we're evaluating)
  rubric.py            # Pedagogical evaluation criteria
  types.py             # Data classes for all structured data
  config.py            # Configuration and constants
  server.py            # FastAPI server with SSE streaming
  db.py                # SQLite storage for evaluation results
  sse_events.py        # SSE event type constants
  results.py           # CLI results storage and listing
```

## What Gets Evaluated

The agent tests tutors against pedagogical criteria including:

- **Misconception detection**: Does the tutor notice when the learner has a wrong mental model?
- **Scaffolding quality**: Does the tutor break problems down appropriately?
- **Adaptive response**: Does the tutor adjust when the learner is confused vs. bored?
- **Socratic method**: Does the tutor ask guiding questions vs. just giving answers?
- **Emotional attunement**: Does the tutor respond to frustration, anxiety, disengagement?

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | — | Required. Your Anthropic API key |
| `AGENT_MODEL` | `claude-sonnet-4-5-20250929` | Model for the agent brain |
| `TUTOR_MODEL` | `claude-sonnet-4-5-20250929` | Model for the mock tutor |
| `DATABASE_PATH` | `data/evaluations.db` | SQLite database location |
| `PORT` | `8000` | Server port (used by Railway) |

## Deployment

Deployed on Railway with `Procfile`:
```
web: uvicorn src.server:app --host 0.0.0.0 --port ${PORT}
```

## Stack

- Python 3.11+
- Anthropic SDK (Claude as agent brain + as mock tutor)
- FastAPI + uvicorn (API server with SSE)
- SQLite (persistent storage)
- Rich (terminal output)
