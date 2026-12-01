# Runbook: High Kafka Consumer Lag

## Symptoms
- Consumer lag steadily increases across partitions on `incident.alerts` or downstream worker topics.
- Processing latency rises while broker CPU remains moderate.

## Safe Diagnostic Checks (Read-Only)
1. Inspect consumer group offset lag and active members.
2. Check worker container logs for slow downstream DB/API calls or partition rebalances.

## Remediation Options (Require Human Sign-Off)
- Scale consumer replicas if throughput is CPU/concurrency-bound.
- Pause non-critical producers or investigate poison-pill messages if a single partition is stuck.
