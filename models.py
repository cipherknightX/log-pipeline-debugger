"""
models.py — Pydantic V2 contract for the 'Distributed Log Pipeline Debugger' environment.

These models define the strict typing rules that govern every interaction between
an AI agent and the OpenEnv simulation. An LLM will read these schema definitions
at runtime; Field descriptions are therefore treated as first-class documentation.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class Observation(BaseModel):
    """
    Represents the full state of the environment as perceived by the AI agent
    at a given timestep. The agent uses this to decide which action to take next.
    """

    step_count: int = Field(
        ...,
        ge=0,
        description=(
            "The zero-indexed number of steps the agent has taken in the current episode. "
            "Increases by 1 on every call to env.step(). Useful for time-budget awareness."
        ),
    )

    current_error_traceback: Optional[str] = Field(
        default=None,
        description=(
            "The Python exception traceback (as a plain string) produced when the agent's "
            "last parser code was executed against the raw logs. None if no exception occurred "
            "or if this is the very first step of an episode."
        ),
    )

    raw_logs_sample: List[str] = Field(
        ...,
        min_length=1,
        description=(
            "A representative sample of the raw, unstructured log lines the parser must handle. "
            "Each element is one log line exactly as it appears in the input stream (including "
            "timestamps, severity levels, service names, and free-form message text). "
            "The agent should study these lines to infer the correct parsing logic."
        ),
    )

    current_parser_code: str = Field(
        ...,
        description=(
            "The current Python source code (or regex pattern string) that is deployed as the "
            "log parser. On the first step this is the 'broken' starter code provided by the task. "
            "On subsequent steps it reflects whatever code the agent submitted in its last "
            "'update_parser' action. The agent should read, understand, and fix or replace this code."
        ),
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "step_count": 0,
                "current_error_traceback": None,
                "raw_logs_sample": [
                    "2024-01-15T08:32:01Z ERROR svc-auth Login failed for user=alice ip=10.0.0.5",
                    "2024-01-15T08:32:02Z INFO  svc-api  Request GET /health latency=12ms status=200",
                ],
                "current_parser_code": "import re\ndef parse(line):\n    return re.match(r'(\\w+)', line).groupdict()",
            }
        }
    }


class Action(BaseModel):
    """
    Represents a single decision made by the AI agent. The agent must always
    return one of these objects in response to an Observation.
    """

    action_type: Literal["update_parser", "noop"] = Field(
        ...,
        description=(
            "Determines what the agent intends to do this step. "
            "'update_parser' — deploy new_parser_code as the active parsing function; "
            "this triggers execution against the raw logs and score evaluation. "
            "'noop' — take no action; the environment state is unchanged and a small "
            "time-penalty reward is applied. Use 'noop' sparingly."
        ),
    )

    new_parser_code: str = Field(
        ...,
        description=(
            "The complete Python source code the agent wants to deploy as the log parser. "
            "Must define a top-level function named 'parse(line: str) -> dict' that accepts "
            "a single raw log line and returns a dictionary of extracted fields. "
            "This field is REQUIRED even for 'noop' actions (pass an empty string or the "
            "current parser verbatim so the schema remains consistent)."
        ),
    )

    @field_validator("new_parser_code")
    @classmethod
    def code_must_not_be_none(cls, v: str) -> str:
        """Ensure the model never receives a null code payload."""
        if v is None:
            raise ValueError("new_parser_code must be a string, not None.")
        return v

    model_config = {
        "json_schema_extra": {
            "example": {
                "action_type": "update_parser",
                "new_parser_code": (
                    "import re\n"
                    "def parse(line: str) -> dict:\n"
                    "    pattern = (\n"
                    "        r'(?P<timestamp>\\S+)\\s+(?P<level>\\w+)\\s+'\n"
                    "        r'(?P<service>\\S+)\\s+(?P<message>.+)'\n"
                    "    )\n"
                    "    m = re.match(pattern, line)\n"
                    "    return m.groupdict() if m else {}\n"
                ),
            }
        }
    }


class Reward(BaseModel):
    """
    The scalar feedback signal returned to the agent after each step.
    Encapsulates both the numeric reward and the episode-termination flag.
    """

    value: float = Field(
        ...,
        gt=0.0,
        lt=1.0,
        description=(
            "A continuous reward score strictly in the open interval (0, 1). "
            "Specifically mapped to (0.05, 0.95) by the soft-scoring formula: "
            "reward = 0.05 + 0.9 * raw_score, where raw_score is the accuracy [0, 1]. "
            "Positive values indicate correct or improving parser behaviour. "
            "~0.95 means all logs were parsed perfectly against the ground truth. "
            "~0.05 means no logs matched or the parser produced no output. "
            "'noop' actions yield 0.059 (soft-mapped from 0.01 raw penalty)."
        ),
    )

    is_done: bool = Field(
        ...,
        description=(
            "True when the episode should terminate after this step. "
            "Termination occurs when: (a) the agent achieves a perfect score (reward >= 0.95), "
            "(b) the maximum step budget is exhausted, or (c) an unrecoverable environment "
            "error is encountered. The caller must invoke env.reset() before the next episode."
        ),
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "value": 0.72,
                "is_done": False,
            }
        }
    }
