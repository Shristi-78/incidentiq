from app.schemas.incident import RecommendedAction, RiskLevel, TriageResult

BLOCKED_PATTERNS = ("rm -rf", "drop database", "delete from", "truncate ", "--force")


def apply_guardrails(triage: TriageResult, confidence_threshold: float = 0.70) -> TriageResult:
    """Deterministically enforce schema safety, risk flags, and escalation thresholds."""
    safe_actions: list[RecommendedAction] = []

    for action in triage.recommended_actions:
        cmd_lower = action.suggested_command_or_check.lower()
        contains_blocked = any(pat in cmd_lower for pat in BLOCKED_PATTERNS)

        # Any blocked pattern or state-changing verb forces HIGH_APPROVAL_REQUIRED
        is_mutating = any(
            verb in cmd_lower for verb in ("restart", "scale", "kill", "stop", "delete", "deploy", "rollback")
        )
        risk = (
            RiskLevel.HIGH_APPROVAL_REQUIRED
            if (contains_blocked or is_mutating or action.risk_level == RiskLevel.HIGH_APPROVAL_REQUIRED)
            else RiskLevel.LOW_READ_ONLY
        )

        sanitized_cmd = (
            "[REDACTED UNSAFE PATTERN - MANUAL RUNBOOK REVIEW REQUIRED]"
            if contains_blocked
            else action.suggested_command_or_check
        )

        safe_actions.append(
            RecommendedAction(
                step_id=action.step_id,
                description=action.description,
                suggested_command_or_check=sanitized_cmd,
                risk_level=risk,
                requires_human_approval=(risk == RiskLevel.HIGH_APPROVAL_REQUIRED),
            )
        )

    escalate = triage.needs_senior_escalation or (triage.confidence < confidence_threshold)

    return TriageResult(
        incident_id=triage.incident_id,
        service_name=triage.service_name,
        severity=triage.severity,
        matched_runbook=triage.matched_runbook,
        probable_root_cause=triage.probable_root_cause,
        confidence=triage.confidence,
        recommended_actions=safe_actions,
        needs_senior_escalation=escalate,
        generated_at=triage.generated_at,
    )
