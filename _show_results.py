import json
data = json.load(open('_results.json', encoding='utf-8'))
for r in data:
    status = "PASS" if r["ok"] else "FAIL"
    print(f"[{status}] {r['name']}")
    if r.get("info"):
        print(f"       {r['info']}")
    if not r["ok"]:
        lines = r["error"].strip().splitlines()
        for line in lines[-10:]:
            print(f"       {line}")
