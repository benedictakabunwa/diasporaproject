# AWS Deployment Guide — Diaspora Project Hub (DPH)
**Repository:** `https://github.com/benedictakabunwa/diasporaproject`

Choose **Option A** for a fast staging/preview deployment on an AWS EC2 instance, or **Option B** for full multi-AZ production on Amazon ECS Fargate, RDS, ElastiCache Redis, and S3.

---

## Option A: Fast Staging on AWS EC2 (Docker Compose)
1. **Launch an EC2 Instance:**
   - Ubuntu 24.04 LTS (`t3.medium` or `t3.large`, `>= 30 GB` gp3 EBS).
   - Security Group inbound rules: `22/tcp` (your IP only), `80/tcp` & `443/tcp` (for Nginx/Caddy TLS reverse proxy). Do **not** expose ports `5432` (PostgreSQL) or `6379` (Redis) to `0.0.0.0/0`.
2. **SSH into EC2 and install Docker + Git:**
   ```bash
   sudo apt-get update && sudo apt-get install -y docker.io docker-compose-plugin git
   sudo usermod -aG docker $USER
   newgrp docker
   ```
3. **Clone the repository and configure `.env.production`:**
   ```bash
   git clone https://github.com/benedictakabunwa/diasporaproject.git
   cd diasporaproject
   cp infrastructure/deployment/.env.production.example infrastructure/deployment/.env.production
   # Edit infrastructure/deployment/.env.production with strong CSPRNG secrets.
   # Keep LIVE_PAYMENTS_ENABLED=false until legal & banking partner approvals exist.
   ```
4. **Start the stack and run Alembic migrations:**
   ```bash
   docker compose -f docker-compose.yml up -d --build
   docker compose -f docker-compose.yml exec backend alembic upgrade head
   ```
5. **Put Nginx or Caddy with Let's Encrypt TLS in front** routing:
   - `api.<domain>` -> `127.0.0.1:8000`
   - `app.<domain>` -> `127.0.0.1:3000`
   - `pro.<domain>` -> `127.0.0.1:3001`
   - `admin.<domain>` -> `127.0.0.1:3002`

---

## Option B: Production AWS (Terraform + GitHub Actions OIDC -> ECS Fargate)
1. **Provision Core AWS Infrastructure (`infrastructure/deployment/terraform/`):**
   ```bash
   cd infrastructure/deployment/terraform
   terraform init
   terraform apply -var="environment=staging" -var="db_password=<STRONG_PASSWORD>"
   ```
2. **Configure GitHub OIDC Role (no long-lived AWS keys in GitHub):**
   - Create an AWS IAM OIDC provider for `token.actions.githubusercontent.com` and an IAM role trusting `repo:benedictakabunwa/diasporaproject:*` with ECR push + ECS update permissions.
   - Add `AWS_DEPLOY_ROLE_ARN` to GitHub repository **Settings -> Secrets and variables -> Actions**.
3. **Deploy via GitHub Actions:**
   - Run **Actions -> Deploy DPH to AWS (ECR + ECS Fargate)** (`staging` or `production`).
4. **Complete [PRODUCTION_READINESS_CHECKLIST.md](../infrastructure/deployment/PRODUCTION_READINESS_CHECKLIST.md)** before enabling `LIVE_PAYMENTS_ENABLED=true`.
