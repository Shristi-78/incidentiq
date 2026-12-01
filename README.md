# OpsGuard: GenAI-Assisted Incident Triage & Runbook Recommendation Pipeline

Prototyping and evaluating first-pass incident triage and runbook recommendation on **synthetic incidents** across an `Alert Ingestion -> Root-Cause Triage -> Human Sign-Off` workflow.

## Key Scope & Guardrails
- **Recommendation-Only Scope:** The pipeline recommends diagnostic and remediation steps; it does **not** automatically execute commands on servers or cloud infrastructure. Every decision ends at human sign-off (`Approve` / `Escalate`) and an **audit log**.
- **Multi-Stage Pipeline (Not Multi-Agent):**
  - `log_parser.py` (Deterministic): Normalizes incoming synthetic alert payloads and extracts key fields.
  - `diagnostic_stage.py` (LLM / Ollama with deterministic fallback): Matches incidents against local Markdown runbooks and produces a structured diagnostic summary.
  - `guardrail.py` (Deterministic): Validates schema compliance and assigns risk tiers (`LOW_READ_ONLY` vs. `HIGH_APPROVAL_REQUIRED`).
- **Event Ingestion:** Uses Apache Kafka (`incident.alerts` topic) to model burst isolation and production-style decoupling, while running locally against simulated CloudWatch alert payloads.
- **Slack Integration:** Uses a Slack App interactivity endpoint / handler (`slack_client.py`) to send structured triage messages and capture `Approve` / `Escalate` actions.

## Project Structure
```text
opsguard-incident-triage/
├── app/
│   ├── main.py
│   ├── consumer.py
│   ├── pipeline/
│   │   ├── log_parser.py
│   │   ├── diagnostic_stage.py
│   │   └── guardrail.py
│   ├── schemas/
│   │   └── incident.py
│   ├── integrations/
│   │   └── slack_client.py
│   └── audit/
│       └── audit_logger.py
├── runbooks/
│   ├── kafka_consumer_lag.md
│   ├── db_connection_pool.md
│   └── http_503_spike.md
├── tests/
│   └── test_pipeline.py
├── .env.example
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## Quick Start (Local / Tests)
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -q
```
