import json
from pathlib import Path

LOG_FILE = Path("telemetry.jsonl")

def log_telemetry(record: dict):
    with LOG_FILE.open("a") as f:
        f.write(json.dumps(record) + "\n")
