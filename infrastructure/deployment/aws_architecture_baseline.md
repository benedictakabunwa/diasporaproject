# AWS-Compatible Deployment Architecture Baseline (Phase 1)

## Target Production Topology
- **Compute:** Amazon ECS Fargate (or EKS) running stateless `dph-backend`, `dph-celery-worker`, and the 3 Next.js web portals behind an Application Load Balancer (ALB) with AWS WAF & TLS 1.3.
- **Database:** Amazon RDS for PostgreSQL 18 (Multi-AZ, KMS encryption at rest, automated snapshots + Point-in-Time Recovery, private subnet only).
- **Cache & Queue Broker:** Amazon ElastiCache for Redis 7 (TLS in-transit, AUTH enabled, private subnet).
- **Private Document Vault:** Amazon S3 with `BlockPublicAccess` enforced across all 4 settings, SSE-KMS encryption, bucket policy restricting access exclusively to the backend IAM role, and presigned expiring URLs (`<= 300s`).
- **Secrets Management:** AWS Secrets Manager injected into task definitions at runtime (zero hardcoded credentials or `.env` files in container images).
- **Regulatory Gate:** `LIVE_PAYMENTS_ENABLED=false` enforced until formal licensed banking partnership, NDPA 2023 audit, and security sign-off are completed.
