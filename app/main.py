import json
import os
from pathlib import Path
from fastapi import FastAPI, Form, HTTPException
from app.audit.audit_logger import append_audit_event
from app.integrations.slack_client import parse_slack_interaction_payload, post_triage_card
from app.pipeline.diagnostic_stage import diagnose_incident
from app.pipeline.guardrail import apply_guardrails
from app.pipeline.log_parser import parse_alert
from app.schemas.incident import RawAlertPayload, SignOffRecord, TriageResult

app = FastAPI(title="OpsGuard Incident Triage API", version="0.1.0")

RUNBOOKS_DIR = Path(os.getenv("RUNBOOKS_DIR", "runbooks"))
AUDIT_LOG_PATH = Path(os.getenv("AUDIT_LOG_PATH", "data/audit_log.jsonl"))


def run_triage_pipeline(alert: RawAlertPayload) -> TriageResult:
    parsed = parse_alert(alert)
    initial = diagnose_incident(
        parsed,
        runbooks_dir=RUNBOOKS_DIR,
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
        timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "5.0")),
    )
    guarded = apply_guardrails(initial)
    append_audit_event("TRIAGE_GENERATED", guarded.model_dump(mode="json"), AUDIT_LOG_PATH)
    post_triage_card(guarded)
    return guarded


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/alerts/ingest", response_model=TriageResult)
def ingest_alert(alert: RawAlertPayload) -> TriageResult:
    return run_triage_pipeline(alert)


@app.post("/slack/interactions", response_model=SignOffRecord)
async def slack_interactions(payload: str = Form(...)) -> SignOffRecord:
    """Slack App interactivity request URL endpoint for button clicks."""
    try:
        parsed_payload = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid Slack interaction JSON") from exc

    record = parse_slack_interaction_payload(parsed_payload)
    append_audit_event("HUMAN_SIGN_OFF", record.model_dump(mode="json"), AUDIT_LOG_PATH)
    return record
