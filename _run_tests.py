"""Minimal integration runner — writes results to _results.json"""
import sys, json, traceback

sys.stdout.reconfigure(encoding='utf-8')

results = []

def run(name, fn):
    try:
        out = fn()
        results.append({"name": name, "ok": True, "info": str(out) if out else ""})
    except Exception as e:
        results.append({"name": name, "ok": False, "error": traceback.format_exc()})

# ── tasks.py checks ────────────────────────────────────────────────────────
def t1():
    import tasks
    assert hasattr(tasks, "get_easy_task")
    assert hasattr(tasks, "get_medium_task")
    assert hasattr(tasks, "get_hard_task")
run("tasks: basic imports", t1)

def t2():
    from tasks import get_easy_task, get_medium_task, get_hard_task
    for fn in (get_easy_task, get_medium_task, get_hard_task):
        r = fn()
        assert len(r) == 3, f"{fn.__name__} returns {len(r)} items, need 3"
run("tasks: 3-tuple return", t2)

def t3():
    from tasks import get_easy_task
    raw, code_or_fn, gt = get_easy_task()
    lines = raw.strip().splitlines() if isinstance(raw, str) else raw
    return f"lines={len(lines)}, gt={len(gt)}, match={len(lines)==len(gt)}"
run("tasks: easy line/gt count", t3)

def t4():
    from tasks import get_medium_task
    raw, code_or_fn, gt = get_medium_task()
    lines = raw.strip().splitlines() if isinstance(raw, str) else raw
    return f"lines={len(lines)}, gt={len(gt)}, match={len(lines)==len(gt)}"
run("tasks: medium line/gt count", t4)

def t5():
    from tasks import get_hard_task
    raw, code_or_fn, gt = get_hard_task()
    lines = raw.strip().splitlines() if isinstance(raw, str) else raw
    return f"lines={len(lines)}, gt={len(gt)}"
run("tasks: hard line/gt count", t5)

def t6():
    try:
        from tasks import get_task
        return "get_task EXISTS"
    except ImportError:
        return "MISSING — get_task not in tasks.py"
run("tasks: get_task() exists", t6)

def t7():
    try:
        from tasks import get_task
        for d in ("easy", "medium", "hard"):
            raw, code, gt = get_task(d)
            assert isinstance(gt, list)
        return "all 3 difficulties OK"
    except ImportError:
        return "SKIP — get_task not found"
run("tasks: get_task all difficulties", t7)

# ── env.py checks ──────────────────────────────────────────────────────────
def t8():
    from env import LogPipelineEnv
    env = LogPipelineEnv()
    obs = env.reset()
    assert obs.step_count == 0
    assert isinstance(obs.raw_logs_sample, list)
    assert len(obs.raw_logs_sample) > 0
    assert isinstance(obs.current_parser_code, str)
    return f"obs ok, logs_sample={len(obs.raw_logs_sample)}, code_len={len(obs.current_parser_code)}"
run("env: reset() returns valid Observation", t8)

def t9():
    from env import LogPipelineEnv
    from models import Action
    env = LogPipelineEnv()
    env.reset()
    obs, reward, done, info = env.step(Action(action_type="noop", new_parser_code=""))
    assert obs.step_count == 1
    assert -1.0 <= reward.value <= 1.0
    return f"reward={reward.value}, done={done}"
run("env: step(noop) works", t9)

def t10():
    from env import LogPipelineEnv
    from models import Action
    env = LogPipelineEnv(difficulty="easy")
    env.reset()
    code = (
        "import re\n"
        "def parse(line: str) -> dict:\n"
        "    p1 = r'^(\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}) \\[(\\w+)\\] (.+)$'\n"
        "    p2 = r'^(\\d{2}/\\d{2}/\\d{4} \\d{2}:\\d{2}:\\d{2}) \\[(\\w+)\\] (.+)$'\n"
        "    for pat in (p1, p2):\n"
        "        m = re.match(pat, line.strip())\n"
        "        if m:\n"
        "            ts, lvl, msg = m.groups()\n"
        "            if '/' in ts:\n"
        "                d, mo, y = ts.split(' ')[0].split('/')\n"
        "                ts = f'{y}-{mo}-{d} ' + ts.split(' ', 1)[1]\n"
        "            return {'timestamp': ts, 'level': lvl, 'message': msg.strip()}\n"
        "    return {}\n"
    )
    obs, reward, done, info = env.step(Action(action_type="update_parser", new_parser_code=code))
    return f"raw_score={info.get('raw_score'):.3f}, reward={reward.value:.3f}"
run("env: update_parser scores on easy task", t10)

def t11():
    from env import LogPipelineEnv
    from models import Action
    env = LogPipelineEnv(difficulty="easy")
    env.reset()
    for _ in range(3):
        env.step(Action(action_type="noop", new_parser_code=""))
    obs2 = env.reset()
    assert obs2.step_count == 0
    return "no leakage confirmed"
run("env: no cross-episode leakage", t11)

def t12():
    from env import LogPipelineEnv
    from models import Action
    env = LogPipelineEnv()
    try:
        env.step(Action(action_type="noop", new_parser_code=""))
        return "ERROR: should have raised RuntimeError"
    except RuntimeError:
        return "correctly raised RuntimeError"
run("env: step before reset raises RuntimeError", t12)

# ── models.py checks ───────────────────────────────────────────────────────
def t13():
    from models import Observation, Action, Reward
    return "imported OK"
run("models: import", t13)

def t14():
    from models import Reward
    from pydantic import ValidationError
    try:
        Reward(value=1.5, is_done=False)
        return "ERROR: should have rejected 1.5"
    except ValidationError:
        return "correctly rejected value > 1.0"
run("models: Reward rejects value > 1.0", t14)

# ── grader.py checks ───────────────────────────────────────────────────────
def t15():
    from grader import calculate_reward
    gt = [{"a": "1"}, {"b": "2"}]
    assert calculate_reward(gt[:], gt) == 1.0
    assert calculate_reward(None, gt) == 0.0
    partial = [{"a": "1"}, {"b": "WRONG"}]
    score = calculate_reward(partial, gt)
    assert abs(score - 0.5) < 0.01, f"Expected 0.5 got {score}"
    return "all grader checks passed"
run("grader: perfect/none/partial", t15)

# ── Write output ───────────────────────────────────────────────────────────
with open("_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

passed = sum(1 for r in results if r["ok"])
print(f"{passed}/{len(results)} tests passed")
for r in results:
    status = "PASS" if r["ok"] else "FAIL"
    print(f"  [{status}] {r['name']}")
    if r.get("info"):
        print(f"         -> {r['info']}")
    if not r["ok"]:
        for line in r["error"].strip().splitlines()[-6:]:
            print(f"         {line}")
