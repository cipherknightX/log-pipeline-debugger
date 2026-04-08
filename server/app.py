from __future__ import annotations
import uvicorn
from typing import Any, Dict, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from env import LogPipelineEnv
from models import Action, Observation, Reward

app = FastAPI(
    title="Log-Pipeline-Debugger",
    description="OpenEnv HTTP interface for the Distributed Log Pipeline Debugger.",
    version="1.0.0",
)

# A single environment instance
_env = LogPipelineEnv()

# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class ResetRequest(BaseModel):
    difficulty: Optional[str] = None

class ResetResponse(BaseModel):
    observation: Observation

class StepRequest(BaseModel):
    action: Action

class StepResponse(BaseModel):
    observation: Observation
    reward: Reward
    done: bool
    info: Dict[str, Any]

# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/reset", response_model=ResetResponse)
def reset(req: ResetRequest = ResetRequest()) -> ResetResponse:
    global _env
    if req.difficulty:
        _env = LogPipelineEnv(difficulty=req.difficulty)
    obs = _env.reset()
    return ResetResponse(observation=obs)

@app.post("/step", response_model=StepResponse)
def step(req: StepRequest) -> StepResponse:
    try:
        obs, reward, done, info = _env.step(req.action)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return StepResponse(observation=obs, reward=reward, done=done, info=info)

@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}

# ---------------------------------------------------------------------------
# Entry Point (Required by OpenEnv)
# ---------------------------------------------------------------------------

def main():
    """Entry point for the OpenEnv multi-mode deployment."""
    uvicorn.run("server.app:app", host="0.0.0.0", port=7860)

if __name__ == "__main__":
    main()