"""
env.py — LogPipelineEnv with a built-in 3-Task Registry and Soft Scoring.

Changes from original
---------------------
* TASK_REGISTRY  — three self-contained tasks (Nginx, JSON, Timestamp).
* reset(task_id) — accepts an integer task_id; uses task_id % 3 so high
                   numbers from the validator never crash.
* Soft scoring   — R_final = 0.05 + 0.9 * R_raw  guarantees the reward
                   is strictly in (0.05, 0.95), never exactly 0.0 or 1.0.
* The existing tasks.py / get_task() integration is preserved as a
  fallback when difficulty= is supplied at construction time.

All original public methods (reset, step, state) retain backward-compatible
signatures; step() still returns (Observation, Reward, bool, dict).
"""

from __future__ import annotations

import io
import json
import random
import re
import textwrap
import traceback
from contextlib import redirect_stdout
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from grader import calculate_reward
from models import Action, Observation, Reward

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DIFFICULTIES: List[str] = ["easy", "medium", "hard"]
MAX_STEPS: int = 20
NOOP_PENALTY: float = 0.01
LOG_SAMPLE_SIZE: int = 10
EXEC_TIMEOUT_SECONDS: float = 5.0


# ---------------------------------------------------------------------------
# ── TASK REGISTRY ──────────────────────────────────────────────────────────
# Each entry is a dict with:
#   raw_logs        : List[str]       — one log line per element
#   broken_code     : str             — intentionally broken starter parser
#   ground_truth    : List[Dict]      — expected parse() output per line
#   description     : str             — human-readable task name
# ---------------------------------------------------------------------------

def _build_task_registry() -> List[Dict[str, Any]]:
    """Build and return the list of 3 built-in tasks."""

    # ── Task 0 ─ Standard Nginx Access Log ──────────────────────────────────
    nginx_logs = [
        '192.168.1.10 - alice [10/Apr/2024:13:55:36 +0000] "GET /index.html HTTP/1.1" 200 1024',
        '10.0.0.5 - bob [10/Apr/2024:13:56:01 +0000] "POST /api/login HTTP/1.1" 401 256',
        '172.16.0.3 - - [10/Apr/2024:13:57:12 +0000] "GET /static/app.js HTTP/1.1" 304 0',
        '192.168.1.22 - carol [10/Apr/2024:13:58:44 +0000] "DELETE /api/users/42 HTTP/1.1" 403 128',
        '10.0.0.8 - dave [10/Apr/2024:13:59:05 +0000] "GET /health HTTP/1.1" 200 64',
        '192.168.1.100 - eve [10/Apr/2024:14:00:11 +0000] "PUT /api/settings HTTP/1.1" 200 512',
        '10.0.0.2 - - [10/Apr/2024:14:01:33 +0000] "GET /favicon.ico HTTP/1.1" 404 128',
        '172.16.0.9 - frank [10/Apr/2024:14:02:57 +0000] "POST /api/orders HTTP/1.1" 201 2048',
    ]
    nginx_gt = [
        {"ip": "192.168.1.10",  "user": "alice", "method": "GET",    "path": "/index.html",    "status": "200", "size": "1024"},
        {"ip": "10.0.0.5",      "user": "bob",   "method": "POST",   "path": "/api/login",     "status": "401", "size": "256"},
        {"ip": "172.16.0.3",    "user": "-",     "method": "GET",    "path": "/static/app.js", "status": "304", "size": "0"},
        {"ip": "192.168.1.22",  "user": "carol", "method": "DELETE", "path": "/api/users/42",  "status": "403", "size": "128"},
        {"ip": "10.0.0.8",      "user": "dave",  "method": "GET",    "path": "/health",        "status": "200", "size": "64"},
        {"ip": "192.168.1.100", "user": "eve",   "method": "PUT",    "path": "/api/settings",  "status": "200", "size": "512"},
        {"ip": "10.0.0.2",      "user": "-",     "method": "GET",    "path": "/favicon.ico",   "status": "404", "size": "128"},
        {"ip": "172.16.0.9",    "user": "frank", "method": "POST",   "path": "/api/orders",    "status": "201", "size": "2048"},
    ]
    # Broken: captures only ip and status, misses user/method/path/size
    nginx_broken = textwrap.dedent("""\
        import re
        def parse(line: str) -> dict:
            # BUG: pattern is too simple — misses user, method, path, size
            m = re.match(r'^(\\S+) .+ (\\d{3}) ', line)
            if m:
                return {"ip": m.group(1), "status": m.group(2)}
            return {}
    """)

    # ── Task 1 ─ Broken / Malformed JSON Log Lines ───────────────────────────
    json_logs = [
        '{"ts":"2024-04-10T14:00:00Z","level":"INFO","msg":"service started","svc":"auth"}',
        '{"ts":"2024-04-10T14:00:05Z","level":"ERROR","msg":"db timeout","svc":"orders"}',
        # trailing comma → invalid JSON
        '{"ts":"2024-04-10T14:00:10Z","level":"WARN","msg":"high cpu","svc":"worker",}',
        '{"ts":"2024-04-10T14:00:15Z","level":"INFO","msg":"cache hit","svc":"api"}',
        # single-quoted keys → invalid JSON
        "{'ts':'2024-04-10T14:00:20Z','level':'DEBUG','msg':'query ok','svc':'db'}",
        '{"ts":"2024-04-10T14:00:25Z","level":"INFO","msg":"request complete","svc":"api"}',
        # unquoted value
        '{"ts":"2024-04-10T14:00:30Z","level":ERROR,"msg":"null ptr","svc":"auth"}',
        '{"ts":"2024-04-10T14:00:35Z","level":"INFO","msg":"shutdown","svc":"worker"}',
    ]
    json_gt = [
        {"ts": "2024-04-10T14:00:00Z", "level": "INFO",  "msg": "service started",  "svc": "auth"},
        {"ts": "2024-04-10T14:00:05Z", "level": "ERROR", "msg": "db timeout",        "svc": "orders"},
        {"ts": "2024-04-10T14:00:10Z", "level": "WARN",  "msg": "high cpu",          "svc": "worker"},
        {"ts": "2024-04-10T14:00:15Z", "level": "INFO",  "msg": "cache hit",         "svc": "api"},
        {"ts": "2024-04-10T14:00:20Z", "level": "DEBUG", "msg": "query ok",          "svc": "db"},
        {"ts": "2024-04-10T14:00:25Z", "level": "INFO",  "msg": "request complete",  "svc": "api"},
        {"ts": "2024-04-10T14:00:30Z", "level": "ERROR", "msg": "null ptr",          "svc": "auth"},
        {"ts": "2024-04-10T14:00:35Z", "level": "INFO",  "msg": "shutdown",          "svc": "worker"},
    ]
    # Broken: calls json.loads directly — crashes on malformed lines
    json_broken = textwrap.dedent("""\
        import json
        def parse(line: str) -> dict:
            # BUG: no error handling; crashes on malformed JSON
            return json.loads(line.strip())
    """)

    # ── Task 2 ─ Timestamp Normalisation → ISO 8601 ──────────────────────────
    ts_logs = [
        "10/Apr/2024:08:00:00 +0000 | INFO  | auth    | Login successful",
        "2024-04-10 08:01:15 | ERROR | db      | Connection refused",
        "04/10/2024 08:02:30 | WARN  | worker  | High memory",
        "Apr 10 2024 08:03:45 | INFO  | api     | Request complete",
        "2024/04/10 08:04:00 | DEBUG | cache   | Cache miss",
        "10-04-2024 08:05:10 | INFO  | auth    | Token refreshed",
        "2024-04-10T08:06:22Z | ERROR | orders  | Payment failed",
        "10.04.2024 08:07:55 | INFO  | worker  | Job done",
    ]
    ts_gt = [
        {"timestamp": "2024-04-10T08:00:00+00:00", "level": "INFO",  "service": "auth",   "message": "Login successful"},
        {"timestamp": "2024-04-10T08:01:15+00:00", "level": "ERROR", "service": "db",     "message": "Connection refused"},
        {"timestamp": "2024-04-10T08:02:30+00:00", "level": "WARN",  "service": "worker", "message": "High memory"},
        {"timestamp": "2024-04-10T08:03:45+00:00", "level": "INFO",  "service": "api",    "message": "Request complete"},
        {"timestamp": "2024-04-10T08:04:00+00:00", "level": "DEBUG", "service": "cache",  "message": "Cache miss"},
        {"timestamp": "2024-04-10T08:05:10+00:00", "level": "INFO",  "service": "auth",   "message": "Token refreshed"},
        {"timestamp": "2024-04-10T08:06:22+00:00", "level": "ERROR", "service": "orders", "message": "Payment failed"},
        {"timestamp": "2024-04-10T08:07:55+00:00", "level": "INFO",  "service": "worker", "message": "Job done"},
    ]
    # Broken: only handles one timestamp format, leaves others as-is
    ts_broken = textwrap.dedent("""\
        import re
        def parse(line: str) -> dict:
            # BUG: only handles ISO format 'YYYY-MM-DD HH:MM:SS', ignores rest
            parts = line.split(' | ')
            if len(parts) < 4:
                return {}
            raw_ts = parts[0].strip()
            level   = parts[1].strip()
            service = parts[2].strip()
            message = parts[3].strip()
            # Only normalises YYYY-MM-DD format — all others returned as-is
            m = re.match(r'^(\\d{4}-\\d{2}-\\d{2}) (\\d{2}:\\d{2}:\\d{2})$', raw_ts)
            if m:
                iso = f'{m.group(1)}T{m.group(2)}+00:00'
            else:
                iso = raw_ts  # BUG: not normalised
            return {'timestamp': iso, 'level': level, 'service': service, 'message': message}
    """)

    return [
        {
            "description": "Task 0 — Nginx Access Log Parser",
            "raw_logs":    nginx_logs,
            "broken_code": nginx_broken,
            "ground_truth": nginx_gt,
        },
        {
            "description": "Task 1 — Malformed JSON Log Repair",
            "raw_logs":    json_logs,
            "broken_code": json_broken,
            "ground_truth": json_gt,
        },
        {
            "description": "Task 2 — Multi-Format Timestamp → ISO 8601",
            "raw_logs":    ts_logs,
            "broken_code": ts_broken,
            "ground_truth": ts_gt,
        },
    ]


# Module-level singleton — built once on import.
TASK_REGISTRY: List[Dict[str, Any]] = _build_task_registry()


# ---------------------------------------------------------------------------
# Soft-scoring helper
# ---------------------------------------------------------------------------

def _soft_score(raw_score: float) -> float:
    """
    Map a raw score ∈ [0, 1] to a soft score strictly in (0.05, 0.95).

    Formula:  R_final = 0.05 + (0.9 × R_raw)

    This guarantees:
        raw_score = 0.0  →  0.05
        raw_score = 1.0  →  0.95
        raw_score = 0.5  →  0.50
    
    Strictly within (0, 1) — never exactly 0.0 or 1.0.
    """
    clamped = max(0.0, min(1.0, raw_score))
    soft_score = 0.05 + 0.9 * clamped
    # Ensure we never return exactly 0.0 or 1.0
    soft_score = max(0.050001, min(0.949999, soft_score))
    return round(soft_score, 6)


# ---------------------------------------------------------------------------
# Safe execution helper  (unchanged from original)
# ---------------------------------------------------------------------------

def _safe_exec_parser(
    parser_code: str,
    raw_logs: List[str],
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """
    Execute *parser_code* against every line in *raw_logs* in a sandboxed
    namespace and return (parsed_records, error_traceback).
    """
    import json as _json
    import re as _re
    import datetime as _datetime

    _ALLOWED_MODULES = {"re", "json", "datetime", "string", "collections", "itertools", "functools"}

    def _restricted_import(name, *args, **kwargs):
        if name not in _ALLOWED_MODULES:
            raise ImportError(f"Import of '{name}' is not allowed in the parser sandbox.")
        return __import__(name, *args, **kwargs)

    SAFE_BUILTINS: Dict[str, Any] = {
        "__import__": _restricted_import,
        "True": True, "False": False, "None": None,
        "len": len, "range": range, "enumerate": enumerate,
        "zip": zip, "map": map, "filter": filter,
        "sorted": sorted, "reversed": reversed,
        "min": min, "max": max, "abs": abs,
        "any": any, "all": all,
        "str": str, "int": int, "float": float, "bool": bool,
        "list": list, "dict": dict, "tuple": tuple, "set": set,
        "isinstance": isinstance, "hasattr": hasattr,
        "getattr": getattr, "setattr": setattr,
        "print": print,
        "ValueError": ValueError, "TypeError": TypeError,
        "KeyError": KeyError, "IndexError": IndexError,
        "AttributeError": AttributeError, "Exception": Exception,
    }

    namespace: Dict[str, Any] = {
        "__builtins__": SAFE_BUILTINS,
        "re": _re,
        "json": _json,
        "datetime": _datetime,
    }

    try:
        captured = io.StringIO()
        with redirect_stdout(captured):
            exec(compile(parser_code, "<agent_parser>", "exec"), namespace)  # noqa: S102
    except Exception:
        return [], traceback.format_exc()

    parse_fn = namespace.get("parse")
    if not callable(parse_fn):
        return [], (
            "NameError: agent code did not define a callable named 'parse'. "
            "Expected: def parse(line: str) -> dict"
        )

    parsed_records: List[Dict[str, Any]] = []
    error_tb: Optional[str] = None

    for line in raw_logs:
        try:
            captured = io.StringIO()
            with redirect_stdout(captured):
                result = parse_fn(line)
            parsed_records.append(result if isinstance(result, dict) else {})
        except Exception:
            tb = traceback.format_exc()
            if error_tb is None:
                error_tb = tb
            parsed_records.append({})

    return parsed_records, error_tb


# ---------------------------------------------------------------------------
# Environment class
# ---------------------------------------------------------------------------

class LogPipelineEnv:
    """
    OpenEnv-compliant environment for the Distributed Log Pipeline Debugger.

    Supports two task-loading modes:
    1. Task-registry mode  — call reset(task_id=<int>).  Loads one of the
       three built-in tasks from TASK_REGISTRY (index = task_id % 3).
    2. Difficulty mode     — pass difficulty= at construction time.  Delegates
       to tasks.get_task() exactly as the original implementation did.
    """

    def __init__(
        self,
        max_steps: int = MAX_STEPS,
        log_sample_size: int = LOG_SAMPLE_SIZE,
        difficulty: Optional[str] = None,
    ) -> None:
        self._max_steps = max_steps
        self._log_sample_size = log_sample_size
        self._fixed_difficulty = difficulty

        # Episode state (undefined until reset() is called)
        self._step_count: int = 0
        self._difficulty: str = ""
        self._task_id: Optional[int] = None
        self._raw_logs: List[str] = []
        self._broken_code: str = ""
        self._ground_truth: List[Dict[str, Any]] = []
        self._current_parser_code: str = ""
        self._last_error_traceback: Optional[str] = None
        self._episode_active: bool = False

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def reset(self, task_id: Optional[int] = None) -> Observation:
        """
        Begin a new episode.

        Parameters
        ----------
        task_id:
            Integer index into TASK_REGISTRY.  Modulo-3 is applied so any
            integer is safe.  When None and difficulty= was set at
            construction, falls back to the original tasks.get_task() path.
            When both are None, task_id is chosen at random (0-2).
        """
        self._step_count = 0
        self._last_error_traceback = None
        self._episode_active = True

        if task_id is not None:
            # ── Registry mode ──────────────────────────────────────────
            self._task_id = task_id % len(TASK_REGISTRY)
            task = TASK_REGISTRY[self._task_id]
            self._difficulty = task["description"]
            self._raw_logs = list(task["raw_logs"])
            self._broken_code = task["broken_code"]
            self._ground_truth = list(task["ground_truth"])
            self._current_parser_code = self._broken_code

        elif self._fixed_difficulty is not None:
            # ── Legacy difficulty mode ─────────────────────────────────
            from tasks import get_task  # type: ignore[import]
            self._task_id = None
            self._difficulty = self._fixed_difficulty
            raw_logs, broken_code, ground_truth = get_task(self._difficulty)
            self._raw_logs = list(raw_logs)
            self._broken_code = broken_code
            self._ground_truth = list(ground_truth)
            self._current_parser_code = broken_code

        else:
            # ── Random registry task ───────────────────────────────────
            chosen = random.randint(0, len(TASK_REGISTRY) - 1)
            return self.reset(task_id=chosen)

        return self._build_observation()

    def step(
        self,
        action: Action,
    ) -> Tuple[Observation, Reward, bool, Dict[str, Any]]:
        """
        Advance the environment by one step.

        Reward uses soft scoring so the value is always in (0.05, 0.95)
        for update_parser actions and the original NOOP_PENALTY for noops.

        Raises
        ------
        RuntimeError
            If called before reset().
        """
        if not self._episode_active:
            raise RuntimeError(
                "step() called on an inactive episode. Call reset() first."
            )

        self._step_count += 1

        # ── noop ──────────────────────────────────────────────────────
        if action.action_type == "noop":
            done = self._step_count >= self._max_steps
            # Apply soft scoring to NOOP penalty to ensure it's strictly in (0.05, 0.95)
            noop_soft = _soft_score(NOOP_PENALTY)
            reward = Reward(value=noop_soft, is_done=done)
            if done:
                self._episode_active = False
            return self._build_observation(), reward, done, {
                "action": "noop",
                "step": self._step_count,
                "score": None,
                "difficulty": self._difficulty,
            }

        # ── update_parser ─────────────────────────────────────────────
        new_code = action.new_parser_code
        parsed_records, error_tb = _safe_exec_parser(new_code, self._raw_logs)

        self._current_parser_code = new_code
        self._last_error_traceback = error_tb

        # Raw accuracy score ∈ [0, 1]
        raw_score: float = calculate_reward(parsed_records, self._ground_truth)

        # ── SOFT SCORING ─────────────────────────────────────────────
        # R_final = 0.05 + (0.9 × R_raw)  →  strictly in (0.05, 0.95)
        soft = _soft_score(raw_score)

        # Convert to the reward space expected by Reward model (0, 1):
        # We store soft directly as the value — it already satisfies gt=0 lt=1.
        # Validators reading the /step JSON response see a float in (0.05, 0.95).
        reward_value = soft  # ∈ (0.05, 0.95)

        perfect = raw_score >= 1.0
        budget_exhausted = self._step_count >= self._max_steps
        done = perfect or budget_exhausted

        if done:
            self._episode_active = False

        reward = Reward(value=reward_value, is_done=done)
        obs = self._build_observation()
        info: Dict[str, Any] = {
            "action": "update_parser",
            "step": self._step_count,
            "raw_score": raw_score,
            "soft_score": soft,
            "reward": reward_value,
            "num_parsed": len(parsed_records),
            "num_ground_truth": len(self._ground_truth),
            "had_error": error_tb is not None,
            "difficulty": self._difficulty,
            "task_id": self._task_id,
            "done_reason": (
                "perfect_score" if perfect
                else "budget_exhausted" if budget_exhausted
                else "ongoing"
            ),
        }
        return obs, reward, done, info

    def state(self) -> Dict[str, Any]:
        """Lightweight snapshot for logging/monitoring."""
        return {
            "step_count": self._step_count,
            "difficulty": self._difficulty,
            "task_id": self._task_id,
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
        sample = self._raw_logs[: self._log_sample_size]
        return Observation(
            step_count=self._step_count,
            current_error_traceback=self._last_error_traceback,
            raw_logs_sample=sample,
            current_parser_code=self._current_parser_code,
        )


# ---------------------------------------------------------------------------
# Quick smoke test  (python env.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("Running LogPipelineEnv smoke test with task registry …\n")

    for tid in range(3):
        env = LogPipelineEnv(max_steps=3)
        obs = env.reset(task_id=tid)
        print(f"Task {tid}: {env.state()['difficulty']}")
        print(f"  logs={len(env._raw_logs)}  gt={len(env._ground_truth)}")
        action = Action(action_type="update_parser", new_parser_code=env._broken_code)
        obs, reward, done, info = env.step(action)
        print(f"  raw_score={info['raw_score']:.3f}  soft={info['soft_score']:.4f}  reward={reward.value:.4f}")
        print()

    print("Soft score bounds check:")
    for r in [0.0, 0.5, 1.0]:
        print(f"  R_raw={r:.1f} → R_final={_soft_score(r):.4f}")

    print("\nSmoke test complete.")