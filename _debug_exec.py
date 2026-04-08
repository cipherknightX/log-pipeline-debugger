"""Debug: trace exactly what _safe_exec_parser returns vs ground truth."""
from dotenv import load_dotenv
load_dotenv()
import os, json
from env import LogPipelineEnv, _safe_exec_parser
from models import Action
from inference import SYSTEM_PROMPT, build_user_prompt, parse_llm_response
from openai import OpenAI

client = OpenAI(
    base_url=os.getenv("API_BASE_URL", "https://router.huggingface.co/v1"),
    api_key=os.getenv("HF_TOKEN"),
)

env = LogPipelineEnv(max_steps=5, difficulty="easy")
obs = env.reset()

# Get LLM response
user_prompt = build_user_prompt(obs, step=1, max_steps=5)
resp = client.chat.completions.create(
    model=os.getenv("MODEL_NAME", "Qwen/Qwen2.5-72B-Instruct"),
    messages=[
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ],
    temperature=0.2,
    max_tokens=2048,
)
raw = resp.choices[0].message.content
action = parse_llm_response(raw)

# Run it through _safe_exec_parser exactly like env.step does
parsed_records, error_tb = _safe_exec_parser(action.new_parser_code, env._raw_logs)

print(f"Total raw logs: {len(env._raw_logs)}")
print(f"Total parsed records: {len(parsed_records)}")
print(f"Total ground truth: {len(env._ground_truth)}")
print(f"Error traceback: {error_tb}")
print()

# Compare first 5
for i in range(min(5, len(parsed_records))):
    print(f"--- Record {i} ---")
    print(f"  Parsed: {parsed_records[i]}")
    print(f"  GT:     {env._ground_truth[i]}")
    from grader import _records_match, _is_valid_record
    if _is_valid_record(parsed_records[i]) and _is_valid_record(env._ground_truth[i]):
        print(f"  Match:  {_records_match(parsed_records[i], env._ground_truth[i])}")
    else:
        print(f"  Valid pred: {_is_valid_record(parsed_records[i])}, Valid GT: {_is_valid_record(env._ground_truth[i])}")

from grader import calculate_reward
score = calculate_reward(parsed_records, env._ground_truth)
print(f"\nFinal score: {score}")
