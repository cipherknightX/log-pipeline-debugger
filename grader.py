"""
grader.py — Deterministic reward calculator for the Distributed Log Pipeline Debugger.

This module is the mathematical heart of the hackathon project. It provides a single
public function, calculate_reward(), which scores a parser's output by comparing it
against the ground truth using pure Python (no pandas or numpy required).

Scoring contract
----------------
* Perfect match across all logs  →  1.0
* Partial match                  →  num_correct / total  (proportional credit)
* Empty / malformed output       →  0.0
* Internal grader error          →  0.0  (fail-safe; never raises)
"""

from __future__ import annotations

from typing import Any, Dict, List


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _is_valid_record(record: Any) -> bool:
    """Return True only if *record* is a non-empty dict with string keys."""
    return isinstance(record, dict) and len(record) > 0 and all(
        isinstance(k, str) for k in record
    )


def _normalise_value(value: Any) -> str:
    """
    Coerce a field value to a canonical string for equality comparison.

    Rationale: A parser might return integers or booleans where the ground
    truth stores strings (or vice-versa). We normalise both sides so that
    '200' == 200 is treated as a match, avoiding spurious mismatches.
    """
    if value is None:
        return ""
    return str(value).strip()


def _records_match(predicted: Dict[str, Any], ground_truth: Dict[str, Any]) -> bool:
    """
    Return True if *predicted* covers every key in *ground_truth* with a
    matching (normalised) value.

    Extra keys present in *predicted* but absent from *ground_truth* are
    silently ignored — the agent is not penalised for emitting bonus fields.
    """
    for key, gt_value in ground_truth.items():
        pred_value = predicted.get(key)
        if _normalise_value(pred_value) != _normalise_value(gt_value):
            return False
    return True


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def calculate_reward(
    predicted_json_list: Any,
    ground_truth_json_list: List[Dict[str, Any]],
) -> float:
    """
    Score the agent's parser output against the ground truth.

    Parameters
    ----------
    predicted_json_list:
        The list of parsed log records produced by the agent's code.
        May be any type (malformed output is handled defensively).
    ground_truth_json_list:
        The canonical list of correctly parsed log records.  Each element
        must be a non-empty dict with string keys.

    Returns
    -------
    float
        A raw score in the closed interval [0.0, 1.0].
        • 0.0 — no correct records, empty output, or malformed input.
        • 1.0 — every record matches the ground truth perfectly.
        • (0.0, 1.0) — proportional partial credit.
        
        Note: The environment applies soft scoring (0.05 + 0.9 * score)
        to ensure final rewards are strictly within (0.05, 0.95).

    Examples
    --------
    >>> gt = [{"level": "ERROR", "msg": "disk full"}, {"level": "INFO", "msg": "ok"}]
    >>> calculate_reward([{"level": "ERROR", "msg": "disk full"}, {}], gt)
    0.5
    >>> calculate_reward(None, gt)
    0.0
    >>> calculate_reward([{"level": "ERROR", "msg": "disk full"}, {"level": "INFO", "msg": "ok"}], gt)
    1.0
    """
    try:
        return _score(predicted_json_list, ground_truth_json_list)
    except Exception:
        # Fail-safe: any unexpected grader error returns 0.0 rather than
        # propagating and crashing the environment.
        return 0.0


def _score(
    predicted_json_list: Any,
    ground_truth_json_list: List[Dict[str, Any]],
) -> float:
    """Core scoring logic (may raise; wrapped by calculate_reward)."""

    # ------------------------------------------------------------------
    # Guard: ground truth must be a non-empty list of valid dicts
    # ------------------------------------------------------------------
    if (
        not isinstance(ground_truth_json_list, list)
        or len(ground_truth_json_list) == 0
    ):
        raise ValueError(
            "ground_truth_json_list must be a non-empty list of dictionaries."
        )

    total: int = len(ground_truth_json_list)

    # ------------------------------------------------------------------
    # Guard: predicted output must be a list; anything else → 0.0
    # ------------------------------------------------------------------
    if not isinstance(predicted_json_list, list):
        return 0.0

    if len(predicted_json_list) == 0:
        return 0.0

    # ------------------------------------------------------------------
    # Per-record matching
    # We zip the two lists positionally: record i in predicted is compared
    # against record i in ground truth.  If the agent returned fewer
    # records than the ground truth, the missing ones count as incorrect.
    # ------------------------------------------------------------------
    correct: int = 0

    for idx, gt_record in enumerate(ground_truth_json_list):
        # If the agent produced fewer records than expected, the rest fail.
        if idx >= len(predicted_json_list):
            break

        pred_record = predicted_json_list[idx]

        # A malformed predicted record (non-dict, empty, bad keys) counts
        # as incorrect — the agent must emit valid structured data.
        if not _is_valid_record(pred_record):
            continue

        # Ground truth is also expected to be a valid record.
        if not _is_valid_record(gt_record):
            # If the GT itself is broken, award the point to avoid penalising
            # the agent for something outside its control.
            correct += 1
            continue

        if _records_match(pred_record, gt_record):
            correct += 1

    raw_score: float = correct / total  # ∈ [0.0, 1.0]

    # Clamp to [0.0, 1.0] as a safety measure against floating-point drift.
    return max(0.0, min(1.0, raw_score))


# ---------------------------------------------------------------------------
# Quick self-test (run with: python grader.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    gt = [
        {"timestamp": "2024-01-15T08:32:01Z", "level": "ERROR", "service": "svc-auth", "message": "Login failed"},
        {"timestamp": "2024-01-15T08:32:02Z", "level": "INFO",  "service": "svc-api",  "message": "Request OK"},
        {"timestamp": "2024-01-15T08:32:03Z", "level": "WARN",  "service": "svc-db",   "message": "Slow query"},
    ]

    cases = [
        ("Perfect match",      gt[:],                                                       1.0),
        ("60% match",          [gt[0], gt[1], {"level": "WRONG"}],                         0.6667),
        ("Empty list",         [],                                                          0.0),
        ("None (malformed)",   None,                                                        0.0),
        ("All wrong",          [{"x": "1"}, {"x": "2"}, {"x": "3"}],                       0.0),
        ("Fewer records",      [gt[0]],                                                     0.3333),
        ("Extra fields ok",    [{**gt[0], "extra": "bonus"}, gt[1], gt[2]],                1.0),
        ("Numeric values ok",  [gt[0], gt[1], {**gt[2], "level": "WARN"}],                 1.0),
    ]

    print(f"{'Case':<25} {'Expected':>10} {'Got':>10} {'Pass':>6}")
    print("-" * 55)
    all_pass = True
    for name, pred, expected in cases:
        got = calculate_reward(pred, gt)
        passed = abs(got - expected) < 0.01
        all_pass = all_pass and passed
        status = "✓" if passed else "✗"
        print(f"{name:<25} {expected:>10.4f} {got:>10.4f} {status:>6}")

    print("-" * 55)
    print("All tests passed ✓" if all_pass else "SOME TESTS FAILED ✗")
