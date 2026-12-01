import os
from typing import Any
import httpx
from app.schemas.incident import SignOffDecision, SignOffRecord, TriageResult


def build_slack_blocks(triage: TriageResult) -> list[dict[str, Any]]:
    """Build Slack Block Kit payload with Approve and Escalate interactive buttons."""
    action_lines = []
    for act in triage.recommended_actions:
        approval_tag = "Approval Required" if act.requires_human_approval else "Read-Only Check"
        action_lines.append(
            f"*{act.step_id}* [{approval_tag}]: {act.description}\n`{act.suggested_command_or_check}`"
        )

    return [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"[{triage.severity.value}] Triage: {triage.incident_id} ({triage.service_name})",
            },
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"*Matched Runbook:* `{triage.matched_runbook}` | "
                    f"*Confidence:* `{triage.confidence:.2f}`\n"
                    f"*Probable Root Cause:* {triage.probable_root_cause}"
                ),
            },
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*Recommended Steps (No Auto-Execution):*\n" + ("\n".join(action_lines) or "None"),
            },
        },
        {
            "type": "actions",
            "block_id": f"signoff_{triage.incident_id}",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Approve Recommendation"},
                    "style": "primary",
                    "action_id": "signoff_approve",
                    "value": triage.incident_id,
                },
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Escalate to Senior SRE"},
                    "style": "danger",
                    "action_id": "signoff_escalate",
                    "value": triage.incident_id,
                },
            ],
        },
    ]


def post_triage_card(triage: TriageResult, channel: str | None = None) -> dict[str, Any]:
    """Post interactive Slack message via Slack App Bot Token (or return dry-run payload if unconfigured)."""
    token = os.getenv("SLACK_BOT_TOKEN", "")
    target_channel = channel or os.getenv("SLACK_DEFAULT_CHANNEL", "#incidents-triage")
    blocks = build_slack_blocks(triage)

    if not token or token.startswith("xoxb-placeholder"):
        return {"status": "simulated", "channel": target_channel, "blocks": blocks}

    with httpx.Client(timeout=5.0) as client:
        resp = client.post(
            "https://slack.com/api/chat.postMessage",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"channel": target_channel, "text": f"Incident {triage.incident_id} triage ready", "blocks": blocks},
        )
        resp.raise_for_status()
        return resp.json()


def parse_slack_interaction_payload(payload: dict[str, Any]) -> SignOffRecord:
    """Handle interactive button clicks sent to Slack App interactivity endpoint / Socket Mode."""
    user_info = payload.get("user", {})
    reviewer = user_info.get("username") or user_info.get("name") or "oncall-engineer"
    actions = payload.get("actions", [])
    first_action = actions[0] if actions else {}
    action_id = first_action.get("action_id", "")
    incident_id = first_action.get("value") or payload.get("incident_id") or "INC-UNKNOWN"

    decision = SignOffDecision.APPROVED if action_id == "signoff_approve" else SignOffDecision.ESCALATED
    return SignOffRecord(
        incident_id=incident_id,
        reviewer=reviewer,
        decision=decision,
        notes="Recorded via Slack interactive button click (recommendation-only mode).",
    )
