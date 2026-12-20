# Production Readiness & Go-Live Gate Checklist
## Diaspora Project Hub (DPH)

No production cutover or live financial activation may proceed until every item below is signed off.

## 1. Regulatory & Legal Sign-Off (Nigeria Initial Market)
- [ ] Executed partnership agreement with a CBN-licensed bank / authorised payment partner (`DPH` remains strictly non-custodial).
- [ ] Legal review confirming compliance with NDPA 2023 (data residency, consent, retention) and CBN/SEC boundaries.
- [ ] `LIVE_PAYMENTS_ENABLED=false` verified for staging/initial soft-launch; flip to `true` only with written Legal + Finance + CTO approval.

## 2. Security & Infrastructure Hardening
- [ ] Upgrade `next` (`14.2.15`) to latest patched `14.2.x` release and run `npm audit` / `pip-audit`.
- [ ] All secrets stored in AWS Secrets Manager / KMS (zero `.env` secrets on disk or in Git).
- [ ] TLS 1.3 enforced at ALB/CloudFront; PostgreSQL RDS and ElastiCache Redis require TLS in transit and KMS encryption at rest.
- [ ] Private S3 bucket Block Public Access enabled; malware scanner integration live.
- [ ] Independent external penetration test completed against OWASP API Top 10.

## 3. Database, Backups & Observability
- [ ] Alembic migrations `0001` through `0007` applied to production RDS PostgreSQL 18.
- [ ] Automated daily encrypted backups + Point-In-Time Recovery (PITR) verified via restore drill.
- [ ] Prometheus/CloudWatch alerts configured for 5xx spikes, rate-limit bursts, ledger imbalances, and reconciliation exceptions.

## 4. Client Applications & E2E QA
- [ ] Playwright E2E suite (`npm run test:e2e`) passing against staging portals.
- [ ] Flutter `flutter test` and release build checks passing for Android (Play Console) & iOS (App Store Connect).
- [ ] Official brand logo assets swapped in place of `DPH_TEMP_LOGO` placeholders.
