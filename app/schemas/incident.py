from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class Severity(str, Enum):
    SEV1 = "SEV1"
    SEV2 = "SEV2"
    SEV3 = "SEV3"


class RiskLevel(str, Enum):
    LOW_READ_ONLY = "LOW_READ_ONLY"
    HIGH_APPROVAL_REQUIRED = "HIGH_APPROVAL_REQUIRED"


class SignOffDecision(str, Enum):
    APPROVED = "APPROVED"
    ESCALATED = "ESCALATED"


class RawAlertPayload(BaseModel):
    source: str = Field(default="simulated-cloudwatch", description="Alert emitter source")
    alarm_name: str
    service_name: str
    region: str = Field(default="ap-south-1")
    severity: Severity = Severity.SEV2
    metric_name: str
    metric_value: float
    threshold: float
    log_excerpt: str = ""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ParsedIncident(BaseModel):
    incident_id: str
    service_name: str
    region: str
    severity: Severity
    error_signature: str
    summary_context: str
    timestamp: datetime


class RecommendedAction(BaseModel):
    step_id: str
    description: str
    suggested_command_or_check: str
    risk_level: RiskLevel
    requires_human_approval: bool


class TriageResult(BaseModel):
    incident_id: str
    service_name: str
    severity: Severity
    matched_runbook: str
    probable_root_cause: str
    confidence: float = Field(ge=0.0, le=1.0)
    recommended_actions: list[RecommendedAction]
    needs_senior_escalation: bool = False
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SignOffRecord(BaseModel):
    incident_id: str
    reviewer: str
    decision: SignOffDecision
    notes: Optional[str] = None
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
