import json
from pathlib import Path
from typing import Any


def append_audit_event(event_type: str, data: dict[str, Any], log_path: Path = Path("data/audit_log.jsonl")) -> Path:
    """Append a structured JSON audit record."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {"event_type": event_type, "data": data}
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, default=str) + "\n")
    return log_path
