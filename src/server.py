"""
FastAPI server for the Synthetic Learner Agent.

Run:
    uvicorn src.server:app --reload

Endpoints:
    POST /evaluate          — start evaluation, streams SSE events
    GET  /results           — list all past evaluations
    GET  /results/{eval_id} — single evaluation report
    GET  /personas          — available personas
    GET  /objectives        — available objectives with rubric descriptions
"""

import asyncio
import json
import traceback
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .types import EvaluationConfig, TestObjective
from .personas import ALL_PERSONAS, get_persona
from .rubric import RUBRIC_DEFINITIONS
from .tutor_client import DEFAULT_TUTOR_PROMPT
from .agent import run_evaluation
from .db import init_db, save_evaluation, get_evaluation, list_evaluations
from .results import report_to_dict
from .sse_events import ERROR


# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Synthetic Learner Agent API",
    description="Evaluate AI tutors using autonomous synthetic learners",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()


# ---------------------------------------------------------------------------
# Request model
# ---------------------------------------------------------------------------

class EvaluateRequest(BaseModel):
    persona: str
    objectives: list[str]
    max_turns: int = 8
    tutor_prompt: Optional[str] = None


# ---------------------------------------------------------------------------
# SSE helper
# ---------------------------------------------------------------------------

def _format_sse(event: str, data: dict) -> str:
    """Format a single SSE message."""
    json_data = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {json_data}\n\n"


# ---------------------------------------------------------------------------
# POST /evaluate — SSE streaming endpoint
# ---------------------------------------------------------------------------

@app.post("/evaluate")
async def evaluate(request: EvaluateRequest):
    """Start an evaluation and stream progress as server-sent events."""
    # Validate persona
    try:
        persona = get_persona(request.persona)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Validate objectives
    objectives = []
    for obj_str in request.objectives:
        try:
            objectives.append(TestObjective(obj_str))
        except ValueError:
            valid = [o.value for o in TestObjective]
            raise HTTPException(
                status_code=400,
                detail=f"Unknown objective: {obj_str}. Valid: {valid}",
            )

    if not objectives:
        raise HTTPException(status_code=400, detail="At least one objective is required")

    config = EvaluationConfig(
        persona=persona,
        objectives=objectives,
        max_turns=request.max_turns,
        target_tutor_prompt=request.tutor_prompt or DEFAULT_TUTOR_PROMPT,
    )

    # Queue bridges the sync callback to the async SSE generator
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def event_callback(event_type: str, data: dict) -> None:
        """Called from the sync worker thread. Pushes to the async queue."""
        loop.call_soon_threadsafe(queue.put_nowait, (event_type, data))

    async def run_in_thread() -> None:
        """Run the synchronous evaluation in a thread, then signal completion."""
        try:
            report = await asyncio.to_thread(run_evaluation, config, event_callback)

            eval_id = save_evaluation(report)
            report_dict = report_to_dict(report)

            loop.call_soon_threadsafe(
                queue.put_nowait,
                ("result", {"id": eval_id, "report": report_dict}),
            )
        except Exception as e:
            loop.call_soon_threadsafe(
                queue.put_nowait,
                (ERROR, {"error": str(e), "traceback": traceback.format_exc()}),
            )
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    async def sse_generator():
        """Yields SSE-formatted strings from the event queue."""
        task = asyncio.create_task(run_in_thread())

        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                event_type, data = item
                yield _format_sse(event_type, data)
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        sse_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# GET /results — list all evaluations
# ---------------------------------------------------------------------------

@app.get("/results")
def results_list():
    """List all past evaluations (summaries without full report data)."""
    return list_evaluations()


# ---------------------------------------------------------------------------
# GET /results/{eval_id} — single evaluation
# ---------------------------------------------------------------------------

@app.get("/results/{eval_id}")
def results_detail(eval_id: str):
    """Get a single evaluation with full report data."""
    result = get_evaluation(eval_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    return result


# ---------------------------------------------------------------------------
# GET /personas — available personas
# ---------------------------------------------------------------------------

@app.get("/personas")
def personas_list():
    """List all available learner personas."""
    return [
        {
            "name": p.name,
            "description": p.description,
            "domain": p.domain,
            "knowledge_level": p.knowledge_level.value,
            "engagement_style": p.engagement_style.value,
            "confidence": p.confidence.value,
            "misconceptions": p.misconceptions,
            "prerequisite_gaps": p.prerequisite_gaps,
        }
        for p in ALL_PERSONAS
    ]


# ---------------------------------------------------------------------------
# GET /objectives — available objectives with rubric
# ---------------------------------------------------------------------------

@app.get("/objectives")
def objectives_list():
    """List all test objectives with rubric descriptions and scoring criteria."""
    return [
        {
            "id": obj.value,
            "name": rubric["name"],
            "description": rubric["description"],
            "scoring": {str(k): v for k, v in rubric["scoring"].items()},
        }
        for obj, rubric in RUBRIC_DEFINITIONS.items()
    ]
