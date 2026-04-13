"""
app.py — FastAPI service wrapper for LogPipelineEnv.

Endpoints
---------
GET  /health          Liveness probe.
POST /reset           Start a new episode.  Accepts optional task_id.
POST /step            Advance the episode by one step.
GET  /state           Current episode state (for monitoring).

Reward contract
---------------
Every response from /step includes a "reward" field that is a float
strictly within (0.05, 0.95) — never exactly 0.0 or 1.0 — thanks to
LogPipelineEnv's built-in soft-scoring formula:
    R_final = 0.05 + (0.9 × R_raw)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from env import TASK_REGISTRY, LogPipelineEnv
from models import Action

# ---------------------------------------------------------------------------
# App and singleton environment
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Log Pipeline Debugger — OpenEnv",
    description=(
        "An RL-style environment where an AI agent iteratively fixes broken "
        "Python log parsers across three distinct task categories."
    ),
    version="1.0.0",
)

# One environment instance per server process.
# For concurrent multi-agent use, replace with a session-keyed dict.
_env = LogPipelineEnv(max_steps=20)


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class ResetRequest(BaseModel):
    """Body for POST /reset."""
    task_id: Optional[int] = Field(
        default=None,
        description=(
            "Index of the task to load from the built-in registry (0, 1, or 2). "
            "Values outside this range are wrapped with modulo-3 automatically. "
            "Omit or pass null to select a random task."
        ),
    )
    max_steps: Optional[int] = Field(
        default=None,
        description="Override the episode step budget.  Defaults to 20.",
    )


class ResetResponse(BaseModel):
    """Response from POST /reset."""
    task_id: int
    task_description: str
    step_count: int
    raw_logs_sample: List[str]
    current_parser_code: str
    num_tasks_available: int


class StepRequest(BaseModel):
    """Body for POST /step."""
    action_type: str = Field(
        ...,
        description="Either 'update_parser' or 'noop'.",
    )
    new_parser_code: str = Field(
        default="",
        description=(
            "Complete Python source defining parse(line: str) -> dict. "
            "Pass an empty string for noop actions."
        ),
    )


class StepResponse(BaseModel):
    """Response from POST /step."""
    step: int
    action: str
    reward: float = Field(
        description="Soft reward strictly in (0.05, 0.95).",
    )
    raw_score: Optional[float] = Field(
        default=None,
        description="Un-transformed accuracy score in [0, 1].",
    )
    soft_score: Optional[float] = Field(
        default=None,
        description="Soft-mapped score in (0.05, 0.95).",
    )
    done: bool
    done_reason: Optional[str]
    had_error: bool
    error_traceback: Optional[str]
    obs_step_count: int
    obs_raw_logs_sample: List[str]
    obs_current_parser_code: str


class StateResponse(BaseModel):
    """Response from GET /state."""
    step_count: int
    difficulty: str
    task_id: Optional[int]
    episode_active: bool
    max_steps: int
    num_raw_logs: int
    num_ground_truth_records: int
    last_error: bool


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health", tags=["system"])
def health() -> Dict[str, str]:
    """Liveness probe — always returns 200 OK."""
    return {"status": "ok", "service": "LogPipelineEnv"}


@app.get("/tasks", tags=["system"])
def list_tasks() -> List[Dict[str, Any]]:
    """Return metadata for all registered tasks."""
    return [
        {
            "task_id": i,
            "description": task["description"],
            "num_logs": len(task["raw_logs"]),
        }
        for i, task in enumerate(TASK_REGISTRY)
    ]


@app.post("/reset", response_model=ResetResponse, tags=["environment"])
def reset(body: ResetRequest = ResetRequest()) -> ResetResponse:
    """
    Start a new episode.

    Accepts an optional ``task_id`` to pin the episode to a specific task.
    If omitted, a random task is selected from the built-in registry.

    The ``task_id`` is always normalised via modulo-3, so passing 7 is
    identical to passing 1.
    """
    # Optionally override max_steps
    if body.max_steps is not None and body.max_steps > 0:
        _env._max_steps = body.max_steps

    obs = _env.reset(task_id=body.task_id)

    # Resolve effective task_id after modulo normalisation
    effective_task_id: int = _env._task_id if _env._task_id is not None else 0
    task_desc: str = _env._difficulty

    return ResetResponse(
        task_id=effective_task_id,
        task_description=task_desc,
        step_count=obs.step_count,
        raw_logs_sample=obs.raw_logs_sample,
        current_parser_code=obs.current_parser_code,
        num_tasks_available=len(TASK_REGISTRY),
    )


@app.post("/step", response_model=StepResponse, tags=["environment"])
def step(body: StepRequest) -> StepResponse:
    """
    Advance the episode by one step.

    The ``reward`` field in the response is always a float strictly between
    0 and 1 (specifically in the open interval (0.05, 0.95)) so it satisfies
    the validator constraint that rejects exact 0.0 or 1.0 values.
    """
    action = Action(
        action_type=body.action_type,  # type: ignore[arg-type]
        new_parser_code=body.new_parser_code,
    )

    try:
        obs, reward, done, info = _env.step(action)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return StepResponse(
        step=info["step"],
        action=info["action"],
        # ── The reward is already soft-scored by the env ────────────────
        # env.step() ensures rewards are in (0.05, 0.95) for both parser updates and noop actions.
        # Extra clamping here as a defensive measure to guarantee HTTP response is always valid.
        reward=max(0.050001, min(0.949999, float(reward.value))),
        raw_score=info.get("raw_score"),
        soft_score=info.get("soft_score"),
        done=done,
        done_reason=info.get("done_reason"),
        had_error=info.get("had_error", False),
        error_traceback=obs.current_error_traceback,
        obs_step_count=obs.step_count,
        obs_raw_logs_sample=obs.raw_logs_sample,
        obs_current_parser_code=obs.current_parser_code,
    )


@app.get("/state", response_model=StateResponse, tags=["environment"])
def state() -> StateResponse:
    """Return the current episode state (for monitoring dashboards)."""
    s = _env.state()
    return StateResponse(**s)


# ---------------------------------------------------------------------------
# Entry point for local development
# ---------------------------------------------------------------------------

def main() -> None:
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=7860, reload=False)


if __name__ == "__main__":
    main()