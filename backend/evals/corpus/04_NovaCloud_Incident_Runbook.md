# NovaCloud Production Incident Runbook

## 1. P1 Outage Immediate Triage
When an alert fires for API HTTP 5xx > 2%, execute the following within 5 minutes:
1. Check health probe: `curl -s https://api.novacloud.io/healthz`
2. Inspect pod status: `kubectl get pods -n novacloud-prod`
3. Roll back faulty deployment: `helm rollback novacloud-api 0`

## 2. Database Failover Protocol
### Primary Neon / Postgres Failover
If primary Postgres stops responding, promote the warm read-replica immediately.
The documented target recovery time (RTO) for database failover is **under 90 seconds**.
Post status updates every 15 minutes in `#ops-war-room` on Slack.

## 3. Security Breach & GDPR Reporting
Any confirmed unauthorized access to customer PII or API keys must be escalated to the
Chief Information Security Officer (CISO) within **60 minutes** of detection.
External regulatory notification (GDPR Article 33) must be filed within **72 hours**.
