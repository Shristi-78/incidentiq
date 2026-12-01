# Runbook: Database Connection Pool Exhaustion

## Symptoms
- Application logs show connection acquisition timeouts or `ConnectionPoolExhausted` errors.
- API latency spikes alongside elevated HTTP 503 responses.

## Safe Diagnostic Checks (Read-Only)
1. Check active vs. max pool connections and long-running queries.
2. Verify whether recent deploys changed concurrency or pool timeout settings.

## Remediation Options (Require Human Sign-Off)
- Roll back recent configuration/code changes if correlated with the spike.
- Restart affected service instances only after checking active transaction impact.
