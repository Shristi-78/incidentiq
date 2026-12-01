# Runbook: HTTP 503 Service Unavailable Spike

## Symptoms
- Elevated HTTP 503 count on API gateway or microservice endpoints.

## Safe Diagnostic Checks (Read-Only)
1. Check upstream dependency health and error rates.
2. Inspect recent container restarts or memory pressure logs.

## Remediation Options (Require Human Sign-Off)
- Shift traffic away from degraded instances or approve controlled service restart.
