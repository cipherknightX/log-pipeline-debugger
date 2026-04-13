from __future__ import annotations

import json
import os
from dotenv import load_dotenv
load_dotenv()
import re
import sys
import textwrap
import time
from typing import Any, Dict, List, Optional

from openai import OpenAI

from env import LogPipelineEnv
from models import Action, Observation, Reward

# ---------------------------------------------------------------------------
# API configuration — edit these or set via environment variables.
# ---------------------------------------------------------------------------

API_BASE_URL: str = os.getenv("API_BASE_URL", "https://router.huggingface.co/v1")
MODEL_NAME: str = os.getenv("MODEL_NAME", "deepseek-ai/DeepSeek-V3-0324")
API_KEY: Optional[str] = os.getenv("HF_TOKEN")

# ---------------------------------------------------------------------------
# Agent hyper-parameters
# ---------------------------------------------------------------------------

MAX_STEPS: int = int(os.environ.get("MAX_STEPS", "20"))
MAX_RETRIES: int = 3          # API call retries on transient failure
RETRY_DELAY_SECONDS: float = 2.0
TEMPERATURE: float = 0.2      # low temp → more deterministic code generation
MAX_NEW_TOKENS: int = 2048

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

SYSTEM_PROMPT: str = textwrap.dedent("""\
    You are a Senior Site Reliability Engineer (SRE) tasked with fixing a
    broken log parsing pipeline.

    YOUR GOAL
    ---------
    You will be shown:
    1. A sample of raw, unstructured log lines produced by a distributed system.
    2. The current broken Python parser that is failing to extract structured
       fields from those logs.
    3. The Python traceback from the last parse attempt (if any).

    Your job is to write a CORRECTED Python function that reliably parses every
    log line into a structured dictionary.

    OUTPUT FORMAT
    -------------
    You MUST respond with a JSON object and nothing else:

    {
      "action_type": "update_parser",
      "new_parser_code": "<complete Python source code as a single string>"
    }

    RULES FOR new_parser_code
    -------------------------
    * Define exactly ONE top-level function: def parse(line: str) -> dict
    * The function must return a dict of extracted fields for the given line.
    * You may import standard library modules (re, json, datetime) at the top
      of the code string. Do NOT import third-party packages.
    * If a line does not match your pattern, return an empty dict {}.
    * The code must be syntactically valid Python 3.10+.
    * Do NOT include markdown fences (``` or ```python) in your response.

    If you cannot improve the parser in this step, respond with:
    {"action_type": "noop", "new_parser_code": ""}
""")


def build_user_prompt(obs: Observation, step: int, max_steps: int) -> str:
    """
    Build the user-turn message sent to the LLM each step.

    Parameters
    ----------
    obs:
        The current Observation from the environment.
    step:
        Current step number (1-indexed for display purposes).
    max_steps:
        Total step budget for this episode.

    Returns
    -------
    str
        A fully-formatted prompt string ready to be sent as the user message.
    """
    parts: List[str] = []

    # ---- Header -----------------------------------------------------------
    parts.append(
        f"=== STEP {step}/{max_steps} ==="
    )

    # ---- Error traceback (if any) -----------------------------------------
    if obs.current_error_traceback:
        parts.append("--- LAST PARSER ERROR ---")
        parts.append(obs.current_error_traceback.strip())
        parts.append("")

    # ---- Raw log sample ---------------------------------------------------
    parts.append("--- RAW LOG SAMPLE ---")
    parts.append("The following lines are representative samples from the live log stream.")
    parts.append("Your parser must handle ALL of these correctly:\n")
    for i, line in enumerate(obs.raw_logs_sample, start=1):
        parts.append(f"  [{i:02d}] {line}")
    parts.append("")

    # ---- Current (broken) parser -----------------------------------------
    parts.append("--- CURRENT PARSER CODE (broken / needs fixing) ---")
    parts.append("```python")
    parts.append(obs.current_parser_code.strip())
    parts.append("```")
    parts.append("")

    # ---- Instruction ------------------------------------------------------
    parts.append(
        "Analyse the log sample and the broken parser above. "
        "Return a corrected parser as a JSON object exactly matching the format "
        "described in the system prompt."
    )

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Logging helpers (OpenEnv automated evaluation)
# ---------------------------------------------------------------------------

def log_start(task: str, env: str, model: str):
    print(f"[START] {json.dumps({'task': task, 'env': env, 'model': model})}", flush=True)


def log_step(step: int, action: str, reward: float, done: bool, error: Optional[str]):
    print(f"[STEP] {json.dumps({'step': step, 'action': action, 'reward': reward, 'done': done, 'error': error})}", flush=True)


def log_end(success: bool, steps: int, score: float, rewards: list[float]):
    print(f"[END] {json.dumps({'success': success, 'steps': steps, 'score': score, 'rewards': rewards})}", flush=True)


# ---------------------------------------------------------------------------
# API wrapper
# ---------------------------------------------------------------------------

def call_llm(
    client: OpenAI,
    messages: List[Dict[str, str]],
) -> str:
    """
    Call the LLM API with retry logic.

    Returns
    -------
    str
        The raw text content of the assistant's response.

    Raises
    ------
    RuntimeError
        If all retries are exhausted.
    """
    last_error: Optional[Exception] = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                temperature=TEMPERATURE,
                max_tokens=MAX_NEW_TOKENS,
            )
            return response.choices[0].message.content or ""
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            print(f"  [API] Attempt {attempt}/{MAX_RETRIES} failed: {exc}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS * attempt)

    raise RuntimeError(
        f"LLM API call failed after {MAX_RETRIES} attempts. "
        f"Last error: {last_error}"
    )


# ---------------------------------------------------------------------------
# Response parser
# ---------------------------------------------------------------------------

def parse_llm_response(raw: str) -> Action:
    """
    Extract an Action from the LLM's raw text response.

    Attempts strict JSON parsing first; falls back to a regex heuristic
    if the model wraps its JSON in markdown fences or prose.

    Returns
    -------
    Action
        A validated Action object.  Falls back to 'noop' on total failure.
    """
    # Strip markdown fences if present.
    cleaned = re.sub(r"```(?:json|python)?", "", raw).strip()
    cleaned = re.sub(r"```", "", cleaned).strip()

    # Attempt 1: direct JSON parse.
    try:
        data = json.loads(cleaned)
        return Action(**data)
    except (json.JSONDecodeError, TypeError, ValueError):
        pass

    # Attempt 2: extract the first {...} block via regex.
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            return Action(**data)
        except (json.JSONDecodeError, TypeError, ValueError):
            pass

    # Fallback: noop to prevent a crash.
    print("  [WARN] Could not parse LLM response as Action; defaulting to noop.")
    return Action(action_type="noop", new_parser_code="")


# ---------------------------------------------------------------------------
# Main agent loop
# ---------------------------------------------------------------------------

def run_agent(
    difficulty: Optional[str] = None,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    Run one complete episode of the LogPipelineEnv agent loop.

    Parameters
    ----------
    difficulty:
        Pass 'easy', 'medium', or 'hard' to pin the task difficulty.
        None selects a random difficulty each episode.
    verbose:
        If True, print step-by-step progress to stdout.

    Returns
    -------
    dict
        Episode summary with keys: total_steps, final_reward, done_reason,
        difficulty.
    """
    if not API_KEY:
        print(
            "[WARN] HF_TOKEN is not set. "
            "Set the HF_TOKEN environment variable to authenticate with the HF router.",
            file=sys.stderr,
        )

    client = OpenAI(
        base_url=API_BASE_URL,
        api_key=API_KEY or "dummy",   # OpenAI client requires a non-empty key
    )

    env = LogPipelineEnv(max_steps=MAX_STEPS, difficulty=difficulty)
    obs: Observation = env.reset()

    # OpenEnv: log episode start
    log_start(task="Log Pipeline Debugging", env="LogPipelineEnv", model=MODEL_NAME)

    if verbose:
        print(f"\n{'='*60}")
        print(f"  Distributed Log Pipeline Debugger")
        print(f"  Model : {MODEL_NAME}")
        print(f"  Diff  : {env.state()['difficulty']}")
        print(f"{'='*60}\n")

    final_reward: float = -1.0
    done_reason: str = "unknown"
    total_steps: int = 0
    reward: Optional[Reward] = None

    # Accumulate conversation history so the LLM can learn from prior errors.
    conversation_history: List[Dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
    ]

    # OpenEnv: collect per-step rewards
    step_rewards: List[float] = []

    for step in range(1, MAX_STEPS + 1):
        # ---- Build conversation messages ----------------------------------
        user_prompt = build_user_prompt(obs, step=step, max_steps=MAX_STEPS)
        conversation_history.append({"role": "user", "content": user_prompt})

        # Keep a sliding window to avoid exceeding context limits.
        # System prompt + last 6 exchanges (12 messages) = 13 messages max.
        if len(conversation_history) > 13:
            conversation_history = (
                [conversation_history[0]]          # system prompt
                + conversation_history[-12:]        # last 6 user+assistant pairs
            )

        if verbose:
            print(f"[Step {step:02d}] Querying {MODEL_NAME} …")

        # ---- Call LLM -----------------------------------------------------
        try:
            raw_response = call_llm(client, conversation_history)
        except RuntimeError as exc:
            print(f"  [ERROR] {exc}")
            break

        if verbose:
            preview = textwrap.shorten(raw_response, width=120, placeholder=" …")
            print(f"  [LLM Response] {preview}")

        # Append assistant response to history for next iteration.
        conversation_history.append({"role": "assistant", "content": raw_response})

        # ---- Parse action -------------------------------------------------
        action = parse_llm_response(raw_response)

        if verbose:
            print(f"  [Action] type={action.action_type}")
            if action.action_type == "update_parser":
                code_preview = textwrap.shorten(
                    action.new_parser_code, width=100, placeholder=" …"
                )
                print(f"  [Code]   {code_preview}")

        # ---- Step environment ---------------------------------------------
        obs, reward, done, info = env.step(action)
        total_steps = step
        done_reason = info.get("done_reason", "unknown")

        # OpenEnv: log this step (raw_response used as action so grader sees generated code)
        step_rewards.append(reward.value)
        log_step(
            step=step,
            action=raw_response,
            reward=reward.value,
            done=done,
            error=obs.current_error_traceback or None,
        )

        if verbose:
            score_str = (
                f"{info['raw_score']:.3f}"
                if info.get("raw_score") is not None
                else "N/A"
            )
            print(
                f"  [Result] raw_score={score_str}  "
                f"reward={reward.value:+.3f}  "
                f"done={done}"
            )
            if obs.current_error_traceback:
                tb_preview = textwrap.shorten(
                    obs.current_error_traceback, width=120, placeholder=" …"
                )
                print(f"  [Error]  {tb_preview}")

        if done:
            final_reward = reward.value
            if verbose:
                print(f"\n  Episode finished — reason: {done_reason}")
            break

    if reward is not None:
        final_reward = reward.value

    summary: Dict[str, Any] = {
        "total_steps": total_steps,
        "final_reward": final_reward,
        "done_reason": done_reason,
        "difficulty": env.state()["difficulty"],
    }

    if verbose:
        print(f"\n{'='*60}")
        print(f"  EPISODE SUMMARY")
        for k, v in summary.items():
            print(f"    {k:<20} {v}")
        print(f"{'='*60}\n")

    # OpenEnv: log episode end
    # final_reward is already soft-mapped by env.step() to (0.05, 0.95)
    # If no steps were taken (e.g., LLM error), default to minimum soft score
    final_score = round(final_reward, 6) if final_reward >= 0 else 0.05
    # Extra safety: ensure score is strictly within (0, 1)
    # Use slightly more conservative bounds to avoid floating point edge cases
    final_score = max(0.050001, min(0.949999, final_score))
    log_end(
        success=final_score >= 0.95,
        steps=total_steps,
        score=final_score,
        rewards=step_rewards,
    )

    return summary


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Run the Log Pipeline Debugger agent."
    )
    parser.add_argument(
        "--difficulty",
        choices=["easy", "medium", "hard"],
        default=None,
        help="Task difficulty level (default: runs all three).",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress step-by-step output.",
    )
    args = parser.parse_args()

    # If a specific difficulty is given, run just that one.
    # Otherwise run all 3 tasks so the validator sees 3 [START]..[END] blocks.
    difficulties = (
        [args.difficulty] if args.difficulty else ["easy", "medium", "hard"]
    )

    for diff in difficulties:
        run_agent(difficulty=diff, verbose=not args.quiet)