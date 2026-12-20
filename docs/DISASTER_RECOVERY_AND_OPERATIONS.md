# Disaster Recovery & Operations Runbook
## Diaspora Project Hub (DPH)

## 1. Recovery Objectives
- **RPO (Recovery Point Objective):** `<= 5 minutes` via PostgreSQL RDS Point-In-Time Recovery (WAL archiving) + daily KMS-encrypted `pg_dump` snapshots.
- **RTO (Recovery Time Objective):** `<= 60 minutes` for full multi-AZ failover or clean restore into a standby database.

## 2. Automated Backup & Restore Drill Schedule
- **Daily:** Automated `infrastructure/deployment/backup_postgres.sh` uploads SHA-256 verified custom dumps to S3 with SSE-KMS (`35-day` retention, `7-year` archive for financial/audit compliance).
- **Monthly:** Execute `infrastructure/deployment/restore_postgres.sh` into an isolated staging DB, confirm `alembic current` matches `0007_reviews_and_ratings`, and verify all project double-entry ledgers satisfy `partner_custody_mirror == project_funding_equity + milestone_payable_authorized`.

## 3. Incident Response & Financial Freeze Protocol
1. **Immediate Containment:** Keep or set `LIVE_PAYMENTS_ENABLED=false` in AWS Secrets Manager / ECS task definition and redeploy backend workers if any payment anomaly or webhook compromise is suspected.
2. **Audit Preservation:** Never truncate or bypass `audit_logs`, `ledger_transactions`, `ledger_entries`, `receipts`, `document_access_logs`, or `messages` (protected by PostgreSQL immutability triggers).
3. **Secret Rotation:** Rotate `JWT_SECRET_KEY`, partner webhook HMAC secrets, and S3/RDS credentials via Secrets Manager; revoke active refresh sessions in `refresh_token_sessions`.
4. **Reconciliation Recovery:** Reconcile partner bank statements against `payment_instructions` via `/admin/finance/reconciliations` before lifting any freeze.
