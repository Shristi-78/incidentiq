from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app.pipeline.guardrail import apply_guardrails
from app.pipeline.log_parser import parse_alert
from app.schemas.incident import RawAlertPayload, RecommendedAction, RiskLevel, Severity, TriageResult


def test_parse_and_ingest_synthetic_alert(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    client = TestClient(app)

    payload = {
        "source": "simulated-cloudwatch",
        "alarm_name": "OrderService-HighConsumerLag",
        "service_name": "order-processor",
        "region": "ap-south-1",
        "severity": "SEV2",
        "metric_name": "ConsumerLagHigh",
        "metric_value": 4500.0,
        "threshold": 1000.0,
        "log_excerpt": "ConsumerLagHigh on partition 2; batch flush delayed",
    }

    resp = client.post("/alerts/ingest", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["service_name"] == "order-processor"
    assert data["matched_runbook"] == "kafka_consumer_lag.md"
    assert len(data["recommended_actions"]) >= 1
    assert (tmp_path / "audit.jsonl").exists()


def test_guardrail_enforces_approval_and_blocks_unsafe_commands() -> None:
    parsed = parse_alert(
        RawAlertPayload(
            alarm_name="DB-Pool-Alert",
            service_name="billing-api",
            severity=Severity.SEV1,
            metric_name="ConnectionPoolExhausted",
            metric_value=98.0,
            threshold=80.0,
            log_excerpt="ConnectionPoolExhausted while acquiring pool connection",
        )
    )
    triage = TriageResult(
        incident_id=parsed.incident_id,
        service_name=parsed.service_name,
        severity=parsed.severity,
        matched_runbook="db_connection_pool.md",
        probable_root_cause="Pool exhaustion",
        confidence=0.88,
        recommended_actions=[
            RecommendedAction(
                step_id="S1",
                description="Restart service",
                suggested_command_or_check="systemctl restart billing-api",
                risk_level=RiskLevel.LOW_READ_ONLY,
                requires_human_approval=False,
            ),
            RecommendedAction(
                step_id="S2",
                description="Dangerous command test",
                suggested_command_or_check="rm -rf /var/log/test",
                risk_level=RiskLevel.LOW_READ_ONLY,
                requires_human_approval=False,
            ),
        ],
    )

    guarded = apply_guardrails(triage)
    assert guarded.recommended_actions[0].risk_level == RiskLevel.HIGH_APPROVAL_REQUIRED
    assert guarded.recommended_actions[0].requires_human_approval is True
    assert "REDACTED" in guarded.recommended_actions[1].suggested_command_or_check
    assert guarded.recommended_actions[1].requires_human_approval is True
