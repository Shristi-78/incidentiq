from pathlib import Path
import json
import httpx
from app.schemas.incident import ParsedIncident, RecommendedAction, RiskLevel, TriageResult


def load_runbooks(runbooks_dir: Path) -> dict[str, str]:
    """Load Markdown runbooks from disk."""
    docs: dict[str, str] = {}
    if not runbooks_dir.exists():
        return docs
    for md_file in sorted(runbooks_dir.glob("*.md")):
        docs[md_file.name] = md_file.read_text(encoding="utf-8")
    return docs


def _fallback_rule_match(incident: ParsedIncident, runbooks: dict[str, str]) -> TriageResult:
    """Deterministic fallback when Ollama is unavailable or times out."""
    sig = incident.error_signature

    if "LAG" in sig or "KAFKA" in sig:
        runbook = "kafka_consumer_lag.md" if "kafka_consumer_lag.md" in runbooks else "default_runbook.md"
        cause = "Consumer processing rate is slower than incoming partition throughput or partition rebalance occurred."
        confidence = 0.82
        actions = [
            RecommendedAction(
                step_id="STEP-1",
                description="Inspect consumer group lag per partition and check recent error logs.",
                suggested_command_or_check="kafka-consumer-groups --describe --group <consumer-group>",
                risk_level=RiskLevel.LOW_READ_ONLY,
                requires_human_approval=False,
            ),
            RecommendedAction(
                step_id="STEP-2",
                description="Scale consumer worker replicas after verifying downstream DB health.",
                suggested_command_or_check="kubectl scale deployment/<worker-deployment> --replicas=<N>",
                risk_level=RiskLevel.HIGH_APPROVAL_REQUIRED,
                requires_human_approval=True,
            ),
        ]
    elif "503" in sig or "TIMEOUT" in sig or "POOL" in sig or "DB" in sig:
        runbook = "db_connection_pool.md" if "db_connection_pool.md" in runbooks else "http_503_spike.md"
        cause = "Upstream latency or database connection pool saturation causing request timeouts / 503 responses."
        confidence = 0.79
        actions = [
            RecommendedAction(
                step_id="STEP-1",
                description="Check active DB connection count, slow queries, and upstream dependency status.",
                suggested_command_or_check="Inspect connection pool metrics & recent 503 trace spans",
                risk_level=RiskLevel.LOW_READ_ONLY,
                requires_human_approval=False,
            ),
            RecommendedAction(
                step_id="STEP-2",
                description="Restart unhealthy service instance after on-call sign-off.",
                suggested_command_or_check="systemctl restart <service-name> (manual sign-off required)",
                risk_level=RiskLevel.HIGH_APPROVAL_REQUIRED,
                requires_human_approval=True,
            ),
        ]
    else:
        runbook = next(iter(runbooks.keys()), "none")
        cause = "Unclassified alert signature; requires manual SRE investigation."
        confidence = 0.55
        actions = [
            RecommendedAction(
                step_id="STEP-1",
                description="Collect recent service logs and recent deployment changes.",
                suggested_command_or_check="Review last 15m application error logs and recent releases",
                risk_level=RiskLevel.LOW_READ_ONLY,
                requires_human_approval=False,
            )
        ]

    return TriageResult(
        incident_id=incident.incident_id,
        service_name=incident.service_name,
        severity=incident.severity,
        matched_runbook=runbook,
        probable_root_cause=cause,
        confidence=confidence,
        recommended_actions=actions,
        needs_senior_escalation=confidence < 0.70,
    )


def diagnose_incident(
    incident: ParsedIncident,
    runbooks_dir: Path = Path("runbooks"),
    ollama_base_url: str = "http://localhost:11434",
    ollama_model: str = "llama3.2:3b",
    timeout_seconds: float = 5.0,
) -> TriageResult:
    """Run LLM-assisted runbook matching with deterministic fallback."""
    runbooks = load_runbooks(runbooks_dir)
    if not runbooks:
        return _fallback_rule_match(incident, runbooks)

    runbook_catalog = "\n\n".join(
        f"--- RUNBOOK: {name} ---\n{content[:1200]}" for name, content in runbooks.items()
    )
    prompt = (
        "You are an incident triage assistant. Match the incident to the best runbook and return ONLY valid JSON "
        "with keys: matched_runbook (string), probable_root_cause (string), confidence (float 0..1), "
        "actions (list of objects with step_id, description, suggested_command_or_check, risk_level in "
        "['LOW_READ_ONLY', 'HIGH_APPROVAL_REQUIRED']). Do not invent destructive commands.\n\n"
        f"Incident: {incident.model_dump_json()}\n\nRunbooks:\n{runbook_catalog}"
    )

    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(
                f"{ollama_base_url.rstrip('/')}/api/generate",
                json={"model": ollama_model, "prompt": prompt, "stream": False, "format": "json"},
            )
            resp.raise_for_status()
            raw_text = resp.json().get("response", "")
            parsed = json.loads(raw_text)

            actions: list[RecommendedAction] = []
            for idx, item in enumerate(parsed.get("actions", []), start=1):
                risk_str = str(item.get("risk_level", "HIGH_APPROVAL_REQUIRED")).upper()
                risk = RiskLevel.LOW_READ_ONLY if risk_str == "LOW_READ_ONLY" else RiskLevel.HIGH_APPROVAL_REQUIRED
                actions.append(
                    RecommendedAction(
                        step_id=str(item.get("step_id") or f"STEP-{idx}"),
                        description=str(item.get("description") or "Review runbook diagnostic step"),
                        suggested_command_or_check=str(item.get("suggested_command_or_check") or "Manual check"),
                        risk_level=risk,
                        requires_human_approval=(risk == RiskLevel.HIGH_APPROVAL_REQUIRED),
                    )
                )

            conf = float(parsed.get("confidence", 0.6))
            conf = max(0.0, min(1.0, conf))
            matched = str(parsed.get("matched_runbook") or next(iter(runbooks.keys())))
            if matched not in runbooks:
                matched = next(iter(runbooks.keys()))

            return TriageResult(
                incident_id=incident.incident_id,
                service_name=incident.service_name,
                severity=incident.severity,
                matched_runbook=matched,
                probable_root_cause=str(parsed.get("probable_root_cause") or "See matched runbook."),
                confidence=conf,
                recommended_actions=actions or _fallback_rule_match(incident, runbooks).recommended_actions,
                needs_senior_escalation=conf < 0.70,
            )
    except Exception:
        return _fallback_rule_match(incident, runbooks)
