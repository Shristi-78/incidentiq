import hashlib
import re
from app.schemas.incident import ParsedIncident, RawAlertPayload


def _extract_error_signature(alert: RawAlertPayload) -> str:
    text = f"{alert.alarm_name} {alert.metric_name} {alert.log_excerpt}"
    match = re.search(r"(HTTP\s*5\d\d|OOMKilled|ConnectionPoolExhausted|ConsumerLagHigh|TimeoutException)", text, re.IGNORECASE)
    if match:
        return match.group(1).upper().replace(" ", "_")
    normalized = re.sub(r"[^a-zA-Z0-9]+", "_", alert.metric_name.strip()).upper().strip("_")
    return normalized or "UNKNOWN_ALERT"


def parse_alert(alert: RawAlertPayload) -> ParsedIncident:
    """Deterministically normalize a simulated alert payload into a ParsedIncident."""
    seed = f"{alert.service_name}:{alert.alarm_name}:{alert.timestamp.isoformat()}"
    incident_id = "INC-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8].upper()
    signature = _extract_error_signature(alert)

    clean_excerpt = " ".join(alert.log_excerpt.split())[:300]
    context = (
        f"Service={alert.service_name} | Region={alert.region} | "
        f"Metric={alert.metric_name} ({alert.metric_value} vs threshold {alert.threshold}) | "
        f"Logs={clean_excerpt or 'No log excerpt provided'}"
    )

    return ParsedIncident(
        incident_id=incident_id,
        service_name=alert.service_name,
        region=alert.region,
        severity=alert.severity,
        error_signature=signature,
        summary_context=context,
        timestamp=alert.timestamp,
    )
