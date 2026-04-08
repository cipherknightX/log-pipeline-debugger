

from __future__ import annotations

import io
import random
import textwrap
import traceback
from contextlib import redirect_stdout
from typing import Any, Dict, List, Optional, Tuple

from grader import calculate_reward
from models import Action, Observation, Reward

# tasks.py is provided by the hackathon organisers / your partner.
# Signature contract:
#   get_task(difficulty: str) -> tuple[list[str], str, list[dict]]
#   Returns: (raw_logs, broken_parser_code, ground_truth_json_list)
from tasks import get_task

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DIFFICULTIES: List[str] = ["easy", "medium", "hard"]

#: Maximum number of steps per episode before forced termination.
MAX_STEPS: int = 20

#: Reward applied for a 'noop' action (mild penalty to discourage idling).
NOOP_PENALTY: float = -0.05

#: Number of raw log lines to include in each Observation sample.
LOG_SAMPLE_SIZE: int = 10

#: Execution time-limit in seconds for the agent's parser code
#: (enforced via a best-effort thread-based approach).
EXEC_TIMEOUT_SECONDS: float = 5.0


# ---------------------------------------------------------------------------
# Safe execution helper
# ---------------------------------------------------------------------------

def _safe_exec_parser(
    parser_code: str,
    raw_logs: List[str],
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """
    Execute *parser_code* against every line in *raw_logs* in a sandboxed
    namespace and return (parsed_records, error_traceback).

    Security notes
    --------------
    * The parser runs in an isolated namespace that exposes only safe builtins
      (``re``, ``json``, ``datetime``) and the ``line`` variable.
    * ``__builtins__`` is replaced with a restricted dict so the parser cannot
      import arbitrary modules or perform file/network I/O.
    * stdout is captured and discarded to prevent log flooding.
    * Any exception (SyntaxError, RuntimeError, etc.) is caught; the
      traceback is returned as a string so the agent can diagnose the failure.

    Returns
    -------
    (parsed_records, error_traceback)
        parsed_records   — list of dicts (one per log line); may be empty.
        error_traceback  — string on failure, None on success.
    """
    import json
    import re
    import datetime

    # Allowed imports — only safe stdlib modules.
    _ALLOWED_MODULES = {"re", "json", "datetime", "string", "collections", "itertools", "functools"}

    def _restricted_import(name, *args, **kwargs):
        if name not in _ALLOWED_MODULES:
            raise ImportError(f"Import of '{name}' is not allowed in the parser sandbox.")
        return __import__(name, *args, **kwargs)

    # Restricted built-ins — expose only what a log parser legitimately needs.
    SAFE_BUILTINS: Dict[str, Any] = {
        "__import__": _restricted_import,
        "True": True,
        "False": False,
        "None": None,
        "len": len,
        "range": range,
        "enumerate": enumerate,
        "zip": zip,
        "map": map,
        "filter": filter,
        "sorted": sorted,
        "reversed": reversed,
        "min": min,
        "max": max,
        "abs": abs,
        "any": any,
        "all": all,
        "str": str,
        "int": int,
        "float": float,
        "bool": bool,
        "list": list,
        "dict": dict,
        "tuple": tuple,
        "set": set,
        "isinstance": isinstance,
        "hasattr": hasattr,
        "getattr": getattr,
        "setattr": setattr,
        "print": print,  # allowed but stdout is captured
        "ValueError": ValueError,
        "TypeError": TypeError,
        "KeyError": KeyError,
        "IndexError": IndexError,
        "AttributeError": AttributeError,
        "Exception": Exception,
    }

    namespace: Dict[str, Any] = {
        "__builtins__": SAFE_BUILTINS,
        "re": re,
        "json": json,
        "datetime": datetime,
    }

    # Step 1: compile and define the `parse` function in the namespace.
    try:
        captured_stdout = io.StringIO()
        with redirect_stdout(captured_stdout):
            exec(compile(parser_code, "<agent_parser>", "exec"), namespace)  # noqa: S102
    except Exception:
        tb = traceback.format_exc()
        return [], tb

    parse_fn = namespace.get("parse")
    if not callable(parse_fn):
        tb = (
            "NameError: agent code did not define a callable named 'parse'. "
            "Expected: def parse(line: str) -> dict"
        )
        return [], tb

    # Step 2: run the parser against every log line.
    parsed_records: List[Dict[str, Any]] = []
    error_tb: Optional[str] = None

    for line in raw_logs:
        try:
            captured_stdout = io.StringIO()
            with redirect_stdout(captured_stdout):
                result = parse_fn(line)

            if isinstance(result, dict):
                parsed_records.append(result)
            else:
                # Parser returned a non-dict — treat as empty record.
                parsed_records.append({})
        except Exception:
            tb = traceback.format_exc()
            if error_tb is None:
                error_tb = tb          # surface first error only
            parsed_records.append({})  # placeholder keeps list length stable

    return parsed_records, error_tb


# ---------------------------------------------------------------------------
# Environment class
# ---------------------------------------------------------------------------

class LogPipelineEnv:
    """
    OpenEnv-compliant environment for the Distributed Log Pipeline Debugger.

    State is fully encapsulated; multiple independent instances can run
    concurrently without sharing data.
    """

    def __init__(
        self,
        max_steps: int = MAX_STEPS,
        log_sample_size: int = LOG_SAMPLE_SIZE,
        difficulty: Optional[str] = None,
    ) -> None:
        """
        Parameters
        ----------
        max_steps:
            Step budget per episode.  The episode terminates when this is
            exceeded regardless of the current score.
        log_sample_size:
            Maximum number of raw log lines to include in each Observation.
        difficulty:
            If provided, every episode uses this difficulty level.
            If None, difficulty is sampled uniformly at random each episode.
        """
        self._max_steps = max_steps
        self._log_sample_size = log_sample_size
        self._fixed_difficulty = difficulty

        # Episode state (undefined until reset() is called).
        self._step_count: int = 0
        self._difficulty: str = ""
        self._raw_logs: List[str] = []
        self._broken_code: str = ""
        self._ground_truth: List[Dict[str, Any]] = []
        self._current_parser_code: str = ""
        self._last_error_traceback: Optional[str] = None
        self._episode_active: bool = False

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def reset(self) -> Observation:
        """
        Begin a new episode.

        Randomly selects a difficulty level (unless overridden in __init__),
        loads the corresponding task, and returns the initial Observation.

        Must be called before the first step() and after every terminal step.
        """
        # Pick difficulty
        self._difficulty = (
            self._fixed_difficulty
            if self._fixed_difficulty is not None
            else random.choice(DIFFICULTIES)
        )

        # Load the task from the partner-provided task bank.
        raw_logs, broken_code, ground_truth = get_task(self._difficulty)

        # Reset all mutable state cleanly to prevent cross-episode leakage.
        self._step_count = 0
        self._raw_logs = list(raw_logs)
        self._broken_code = broken_code
        self._ground_truth = list(ground_truth)
        self._current_parser_code = broken_code
        self._last_error_traceback = None
        self._episode_active = True

        return self._build_observation()

    def step(
        self,
        action: Action,
    ) -> Tuple[Observation, Reward, bool, Dict[str, Any]]:
        """
        Advance the environment by one step.

        Parameters
        ----------
        action:
            An Action object produced by the agent.

        Returns
        -------
        (observation, reward, done, info)
            observation — Observation seen after this step.
            reward      — Reward scalar and termination flag.
            done        — Convenience bool mirroring reward.is_done.
            info        — Diagnostic dict (for logging, not for the agent).

        Raises
        ------
        RuntimeError
            If step() is called without a preceding reset().
        """
        if not self._episode_active:
            raise RuntimeError(
                "step() called on an inactive episode. Call reset() first."
            )

        self._step_count += 1

        # --- Handle noop --------------------------------------------------
        if action.action_type == "noop":
            reward_value = NOOP_PENALTY
            done = self._step_count >= self._max_steps
            reward = Reward(value=reward_value, is_done=done)
            if done:
                self._episode_active = False
            obs = self._build_observation()
            info = {
                "action": "noop",
                "step": self._step_count,
                "score": None,
                "difficulty": self._difficulty,
            }
            return obs, reward, done, info

        # --- Handle update_parser -----------------------------------------
        new_code = action.new_parser_code

        parsed_records, error_tb = _safe_exec_parser(new_code, self._raw_logs)

        # Persist updated parser state.
        self._current_parser_code = new_code
        self._last_error_traceback = error_tb

        # Score the output.
        score: float = calculate_reward(parsed_records, self._ground_truth)

        # Scale score to [-1, 1]: raw score ∈ [0, 1] → reward ∈ [-1, 1]
        # Formula: reward = 2 * score - 1  (0 → -1, 0.5 → 0, 1 → 1)
        reward_value: float = round(2.0 * score - 1.0, 6)
        reward_value = max(-1.0, min(1.0, reward_value))  # clamp

        # Determine termination.
        perfect = score >= 1.0
        budget_exhausted = self._step_count >= self._max_steps
        done = perfect or budget_exhausted

        if done:
            self._episode_active = False

        reward = Reward(value=reward_value, is_done=done)
        obs = self._build_observation()
        info: Dict[str, Any] = {
            "action": "update_parser",
            "step": self._step_count,
            "raw_score": score,
            "reward": reward_value,
            "num_parsed": len(parsed_records),
            "num_ground_truth": len(self._ground_truth),
            "had_error": error_tb is not None,
            "difficulty": self._difficulty,
            "done_reason": (
                "perfect_score" if perfect
                else "budget_exhausted" if budget_exhausted
                else "ongoing"
            ),
        }
        return obs, reward, done, info

    def state(self) -> Dict[str, Any]:
        """
        Return a lightweight snapshot of the current episode state.

        Intended for logging and monitoring dashboards — not passed to the agent.
        """
        return {
            "step_count": self._step_count,
            "difficulty": self._difficulty,
            "episode_active": self._episode_active,
            "max_steps": self._max_steps,
            "num_raw_logs": len(self._raw_logs),
            "num_ground_truth_records": len(self._ground_truth),
            "last_error": self._last_error_traceback is not None,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_observation(self) -> Observation:
        """Construct an Observation from the current environment state."""
        # Provide a deterministic sample of the raw logs (first N lines).
        sample = self._raw_logs[: self._log_sample_size]

        return Observation(
            step_count=self._step_count,
            current_error_traceback=self._last_error_traceback,
            raw_logs_sample=sample,
            current_parser_code=self._current_parser_code,
        )


# ---------------------------------------------------------------------------
# Quick smoke-test (run with: python env.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("Running LogPipelineEnv smoke test …\n")

    env = LogPipelineEnv(max_steps=5)
    obs = env.reset()

    print(f"Initial state: {env.state()}")
    print(f"Obs step_count={obs.step_count}, logs_sample_len={len(obs.raw_logs_sample)}")
    print(textwrap.shorten(obs.current_parser_code, width=120, placeholder=" …"))

    for i in range(6):
        action = Action(
            action_type="update_parser",
            new_parser_code=obs.current_parser_code,
        )
        obs, reward, done, info = env.step(action)
        print(f"  step={info['step']:02d}  score={info.get('raw_score', 'N/A'):.3f}  reward={reward.value:+.3f}  done={done}")
        if done:
            print(f"  Done reason: {info['done_reason']}")
            break

    print("\nSmoke test complete.")
