# Synthetic Learner Agent

## What This Is
A Python-based AI agent that autonomously evaluates AI tutoring systems. It roleplays as a synthetic learner (with specific misconceptions, knowledge gaps, and behavioral traits), interacts with a target AI tutor via real API calls, and produces a structured evaluation report with scores and recommendations.

This is a **real agent** — not a chatbot or prompt chain. It uses Claude's tool-use (function calling) to make autonomous decisions in a loop: what to say, when to pivot strategy, when to stop, and how to score.

## Relationship to Synthetic Learner Generator
This project evolved from the Synthetic Learner Generator (a Next.js app that generates learner personas and runs simulated conversations). The Generator is a **tool** — it creates personas and lets users chat with them. This project is an **agent** — it takes those personas and gives them autonomy to evaluate tutors.

The Generator's persona engine is simplified here into `personas.py`. The full template engine could be ported later.

## Stack
- **Python 3.11+**
- **Anthropic SDK** (Claude as agent brain + as mock tutor for testing)
- **FastAPI** + **uvicorn** for the API server with SSE streaming
- **Rich** for terminal output
- **python-dotenv** for env management
- **SQLite** for persistent evaluation storage (no extra infra needed)

## Commands
- `python -m src.main` — run a default evaluation (Marcus persona, 3 objectives, 8 turns)
- `python -m src.results` — list all past evaluation results with scores
- `uvicorn src.server:app --reload` — run the API server (default port 8000)
- `uvicorn src.server:app --host 0.0.0.0 --port $PORT` — run for Railway deployment
- `pip install -r requirements.txt` — install dependencies
- `python -m venv venv && source venv/bin/activate` — set up virtual environment

## Architecture

### The Agent Loop (`src/agent.py`)
This is the core. It works like this:
1. Claude gets a system prompt with: the learner persona, evaluation objectives, and scoring rubric
2. Claude gets 4 tools it can call: `send_message_to_tutor`, `observe_and_score_response`, `update_strategy`, `conclude_evaluation`
3. The loop runs — Claude decides which tool to call each iteration
4. `send_message_to_tutor` makes a **real API call** to a separate Claude instance (the tutor)
5. Tool results are fed back to the agent for the next decision
6. Loop continues until the agent calls `conclude_evaluation` or hits max turns
7. Output is a structured `EvaluationReport`

### File Map
| File | Purpose |
|------|---------|
| `src/main.py` | Entry point — configures persona, objectives, runs evaluation, prints report |
| `src/agent.py` | Core agent loop — system prompt builder + tool-use orchestration |
| `src/tools.py` | Tool definitions (Anthropic tool-use schema) — the actions the agent can take |
| `src/personas.py` | Learner persona definitions + simple prompt compiler |
| `src/tutor_client.py` | Interface to the target tutor (wraps Claude API call; swappable) |
| `src/rubric.py` | Pedagogical evaluation criteria and scoring rubrics |
| `src/server.py` | FastAPI server — SSE streaming, REST endpoints |
| `src/db.py` | SQLite storage for evaluation results |
| `src/sse_events.py` | SSE event type constants and callback type alias |
| `src/results.py` | CLI results storage, Markdown/JSON/text formatting, listing past evaluations |
| `src/types.py` | Dataclasses for all structured data (personas, messages, observations, scores, reports) |
| `src/config.py` | Anthropic client setup, model selection, constants |

### Key Design Decisions
- **Tool use is the agentic mechanism.** The agent doesn't just generate text — it calls functions that have real effects (sending messages, recording observations, pivoting strategy). Claude decides which tools to call and when.
- **Two separate Claude instances.** The agent brain and the mock tutor are separate API calls with separate system prompts. They don't share context.
- **TutorClient is an interface.** Currently wraps a Claude API call, but designed to be swapped for any tutor (HTTP API, chatbot, etc.).
- **Rubrics are in the system prompt.** The agent sees the full scoring rubric so it knows what to look for. This is intentional — the agent needs to understand what "good tutoring" means.
- **Rich terminal output.** The agent's thinking, conversation, observations, and strategy pivots are all visible in the terminal. This is both for debugging and for live demos.

### What Makes This an Agent (Not a Chatbot)
1. **Tool use** — takes actions via function calling, not just generating text
2. **Autonomous decisions** — decides what to say, when to pivot, when to stop
3. **Goal-directed** — pursuing evaluation objectives, not just responding
4. **Adaptive** — changes strategy based on tutor behavior
5. **Produces structured output** — evaluation report with scores, not just conversation

## Environment
- `ANTHROPIC_API_KEY` in `.env`
- `AGENT_MODEL` — model for the agent brain (default: claude-sonnet-4-5-20250929)
- `TUTOR_MODEL` — model for the mock tutor (default: claude-sonnet-4-5-20250929)
- `DATABASE_PATH` — path to SQLite database (default: `data/evaluations.db`)
- `PORT` — server port for Railway deployment (default: 8000)

## Extending This

### Add a new persona
Add a new `LearnerPersona` instance in `src/personas.py` and add it to `ALL_PERSONAS`.

### Add a new evaluation objective
1. Add the objective to `TestObjective` enum in `src/types.py`
2. Add the rubric definition in `src/rubric.py`
3. Include it in the `objectives` list in `src/main.py`

### Test against a real tutor
Replace or extend `TutorClient` in `src/tutor_client.py` to call your actual tutor's API instead of the mock Claude tutor.

### Add a web UI
The API server (`src/server.py`) is ready for a frontend. `POST /evaluate` streams SSE events for live display. `GET /results` and `GET /results/{id}` provide evaluation history. Use `@microsoft/fetch-event-source` or similar for POST+SSE consumption.

## Style Guidelines
- Type hints on all function signatures
- Dataclasses for structured data (not dicts)
- Comments explain *why*, not *what*
- Keep the agent loop readable — it's the centerpiece
