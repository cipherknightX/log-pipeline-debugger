"""
Integration test suite for the Distributed Log Pipeline Debugger.
Run with: python _integration_test.py
"""
import sys
import traceback

PASS = "PASS"
FAIL = "FAIL"
results = []

def check(name, fn):
    try:
        fn()
        results.append((PASS, name, ""))
        return True
    except Exception as e:
        results.append((FAIL, name, traceback.format_exc()))
        return False

# ── 1. tasks.py API surface ────────────────────────────────────────────────
def test_tasks_import():
    import tasks
    assert hasattr(tasks, "get_easy_task"), "Missing get_easy_task"
    assert hasattr(tasks, "get_medium_task"), "Missing get_medium_task"
    assert hasattr(tasks, "get_hard_task"), "Missing get_hard_task"

def test_tasks_return_signature():
    from tasks import get_easy_task, get_medium_task, get_hard_task
    for fn in (get_easy_task, get_medium_task, get_hard_task):
        result = fn()
        assert len(result) == 3, f"{fn.__name__} must return a 3-tuple, got {len(result)}"

def test_tasks_return_types():
    from tasks import get_easy_task, get_medium_task, get_hard_task
    for fn in (get_easy_task, get_medium_task, get_hard_task):
        raw, code_or_fn, gt = fn()
        # raw_logs: string or list?
        assert isinstance(raw, (str, list)), f"{fn.__name__} raw_logs must be str or list"
        # ground_truth: list of dicts
        assert isinstance(gt, list), f"{fn.__name__} ground_truth must be list"
        assert all(isinstance(r, dict) for r in gt), f"{fn.__name__} GT entries must be dicts"

def test_easy_counts():
    from tasks import get_easy_task
    raw, _, gt = get_easy_task()
    lines = raw.strip().splitlines() if isinstance(raw, str) else raw
    assert len(lines) == len(gt), (
        f"EASY: log lines ({len(lines)}) != ground truth entries ({len(gt)})"
    )

def test_medium_counts():
    from tasks import get_medium_task
    raw, _, gt = get_medium_task()
    lines = raw.strip().splitlines() if isinstance(raw, str) else raw
    assert len(lines) == len(gt), (
        f"MEDIUM: log lines ({len(lines)}) != ground truth entries ({len(gt)})"
    )

# ── 2. env.py get_task adapter ─────────────────────────────────────────────
def test_get_task_exists():
    try:
        from tasks import get_task
    except ImportError:
        raise AssertionError("tasks.py is missing the required get_task(difficulty) function")

def test_get_task_all_difficulties():
    from tasks import get_task
    for d in ("easy", "medium", "hard"):
        raw, code, gt = get_task(d)
        assert isinstance(gt, list), f"get_task('{d}') GT must be list"

# ── 3. env.py env lifecycle ────────────────────────────────────────────────
def test_env_reset():
    from env import LogPipelineEnv
    env = LogPipelineEnv()
    obs = env.reset()
    assert obs.step_count == 0
    assert isinstance(obs.raw_logs_sample, list)
    assert len(obs.raw_logs_sample) > 0
    assert isinstance(obs.current_parser_code, str)

def test_env_step_noop():
    from env import LogPipelineEnv
    from models import Action
    env = LogPipelineEnv()
    env.reset()
    action = Action(action_type="noop", new_parser_code="")
    obs, reward, done, info = env.step(action)
    assert obs.step_count == 1
    assert -1.0 <= reward.value <= 1.0
    assert isinstance(done, bool)
    assert "action" in info

def test_env_step_update_parser():
    from env import LogPipelineEnv
    from models import Action
    env = LogPipelineEnv(difficulty="easy")
    obs = env.reset()
    code = """
import re
def parse(line: str) -> dict:
    p1 = r'^(\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}) \\[(\\w+)\\] (.+)$'
    p2 = r'^(\\d{2}/\\d{2}/\\d{4} \\d{2}:\\d{2}:\\d{2}) \\[(\\w+)\\] (.+)$'
    for pat in (p1, p2):
        m = re.match(pat, line.strip())
        if m:
            ts, lvl, msg = m.groups()
            if '/' in ts:
                d, mo, y = ts.split(' ')[0].split('/')
                ts = f'{y}-{mo}-{d} {ts.split()[1]}'
            return {'timestamp': ts, 'level': lvl, 'message': msg.strip()}
    return {}
"""
    action = Action(action_type="update_parser", new_parser_code=code)
    obs2, reward, done, info = env.step(action)
    assert -1.0 <= reward.value <= 1.0
    assert "raw_score" in info
    print(f"       easy score={info['raw_score']:.3f}")

def test_env_state():
    from env import LogPipelineEnv
    env = LogPipelineEnv()
    env.reset()
    s = env.state()
    assert "step_count" in s
    assert "difficulty" in s
    assert "episode_active" in s

def test_env_no_cross_episode_leakage():
    from env import LogPipelineEnv
    from models import Action
    env = LogPipelineEnv(difficulty="easy")
    env.reset()
    for _ in range(3):
        env.step(Action(action_type="noop", new_parser_code=""))
    obs2 = env.reset()
    assert obs2.step_count == 0, "step_count must reset to 0 after reset()"

def test_env_step_without_reset_raises():
    from env import LogPipelineEnv
    from models import Action
    env = LogPipelineEnv()
    try:
        env.step(Action(action_type="noop", new_parser_code=""))
        raise AssertionError("Expected RuntimeError but none was raised")
    except RuntimeError:
        pass  # expected

# ── 4. models.py validation ────────────────────────────────────────────────
def test_models_import():
    from models import Observation, Action, Reward

def test_observation_valid():
    from models import Observation
    obs = Observation(
        step_count=0,
        current_error_traceback=None,
        raw_logs_sample=["line1", "line2"],
        current_parser_code="def parse(line): return {}"
    )
    assert obs.step_count == 0

def test_action_valid():
    from models import Action
    a = Action(action_type="update_parser", new_parser_code="def parse(l): return {}")
    assert a.action_type == "update_parser"

def test_reward_clamped():
    from models import Reward
    r = Reward(value=1.0, is_done=True)
    assert r.value == 1.0

def test_reward_rejects_out_of_range():
    from models import Reward
    from pydantic import ValidationError
    try:
        Reward(value=1.5, is_done=False)
        raise AssertionError("Should have raised ValidationError for value > 1.0")
    except ValidationError:
        pass

# ── 5. grader.py ─────────────────────────────────────────────────────────
def test_grader_perfect():
    from grader import calculate_reward
    gt = [{"level": "INFO", "msg": "ok"}, {"level": "ERROR", "msg": "bad"}]
    assert calculate_reward(gt[:], gt) == 1.0

def test_grader_none_is_zero():
    from grader import calculate_reward
    gt = [{"a": "1"}]
    assert calculate_reward(None, gt) == 0.0

def test_grader_partial():
    from grader import calculate_reward
    gt = [{"a": "1"}, {"b": "2"}, {"c": "3"}]
    pred = [{"a": "1"}, {"b": "WRONG"}, {"c": "3"}]
    score = calculate_reward(pred, gt)
    assert abs(score - 2/3) < 0.01, f"Expected ~0.667, got {score}"

# ── Runner ────────────────────────────────────────────────────────────────
tests = [
    ("tasks.py: import",                     test_tasks_import),
    ("tasks.py: return signature (3-tuple)", test_tasks_return_signature),
    ("tasks.py: return types",               test_tasks_return_types),
    ("tasks.py: easy log/gt count match",    test_easy_counts),
    ("tasks.py: medium log/gt count match",  test_medium_counts),
    ("tasks.py: get_task() function exists", test_get_task_exists),
    ("tasks.py: get_task() all difficulties",test_get_task_all_difficulties),
    ("env.py:   reset() returns Observation",test_env_reset),
    ("env.py:   step() noop",                test_env_step_noop),
    ("env.py:   step() update_parser",       test_env_step_update_parser),
    ("env.py:   state() keys",               test_env_state),
    ("env.py:   no cross-episode leakage",   test_env_no_cross_episode_leakage),
    ("env.py:   step() before reset raises", test_env_step_without_reset_raises),
    ("models.py: import",                    test_models_import),
    ("models.py: Observation valid",         test_observation_valid),
    ("models.py: Action valid",              test_action_valid),
    ("models.py: Reward clamped at 1.0",     test_reward_clamped),
    ("models.py: Reward rejects >1.0",       test_reward_rejects_out_of_range),
    ("grader.py: perfect -> 1.0",             test_grader_perfect),
    ("grader.py: None input -> 0.0",          test_grader_none_is_zero),
    ("grader.py: partial credit",            test_grader_partial),
]

if __name__ == "__main__":
    print(f"\n{'='*65}")
    print(f"  Integration Test Suite - Distributed Log Pipeline Debugger")
    print(f"{'='*65}\n")

    failures = []
    for name, fn in tests:
        ok = check(name, fn)
        status, _, tb = results[-1]
        print(f"  {status}  {name}")
        if not ok:
            failures.append((name, tb))

    print(f"\n{'='*65}")
    passed = sum(1 for s, _, _ in results if s == PASS)
    total  = len(results)
    print(f"  Result: {passed}/{total} tests passed")
    if failures:
        print(f"\n  FAILURES:")
        for name, tb in failures:
            print(f"\n  ── {name} ──")
            for line in tb.strip().splitlines():
                print(f"     {line}")
    print(f"{'='*65}\n")
    sys.exit(0 if not failures else 1)
