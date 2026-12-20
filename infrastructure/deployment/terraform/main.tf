terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

provider "aws" {
  region = var.aws_region
  default_tags {
    tags = {
      Project     = "DiasporaProjectHub"
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}

# 1. VPC & Isolated Subnets
resource "aws_vpc" "dph" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags                 = { Name = "dph-${var.environment}-vpc" }
}

resource "aws_internet_gateway" "dph" {
  vpc_id = aws_vpc.dph.id
}

resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.dph.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 4, count.index)
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true
  tags                    = { Name = "dph-${var.environment}-public-${count.index + 1}" }
}

resource "aws_subnet" "private" {
  count             = 2
  vpc_id            = aws_vpc.dph.id
  cidr_block        = cidrsubnet(var.vpc_cidr, 4, count.index + 4)
  availability_zone = data.aws_availability_zones.available.names[count.index]
  tags              = { Name = "dph-${var.environment}-private-${count.index + 1}" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.dph.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.dph.id
  }
}

resource "aws_route_table_association" "public" {
  count          = 2
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

# 2. Private S3 Document Vault (Zero public access, SSE-KMS encrypted)
resource "aws_kms_key" "vault" {
  description             = "DPH Private Document Vault & Secrets KMS key"
  enable_key_rotation     = true
  deletion_window_in_days = 30
}

resource "aws_s3_bucket" "private_vault" {
  bucket = "dph-${var.environment}-private-vault-${var.aws_region}"
}

resource "aws_s3_bucket_public_access_block" "private_vault" {
  bucket                  = aws_s3_bucket.private_vault.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "private_vault" {
  bucket = aws_s3_bucket.private_vault.id
  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = aws_kms_key.vault.arn
      sse_algorithm     = "aws:kms"
    }
  }
}

resource "aws_s3_bucket_versioning" "private_vault" {
  bucket = aws_s3_bucket.private_vault.id
  versioning_configuration {
    status = "Enabled"
  }
}

# 3. Amazon ECR Repositories (Backend + 3 Next.js Portals)
locals {
  ecr_repos = [
    "dph-backend",
    "dph-investor-portal",
    "dph-professional-portal",
    "dph-admin-portal",
  ]
}

resource "aws_ecr_repository" "services" {
  for_each             = toset(local.ecr_repos)
  name                 = each.value
  image_tag_mutability = "MUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
}

# 4. Amazon RDS PostgreSQL (Private subnet, KMS encrypted, PITR backups)
resource "aws_db_subnet_group" "dph" {
  name       = "dph-${var.environment}-db-subnets"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_security_group" "db" {
  name   = "dph-${var.environment}-db-sg"
  vpc_id = aws_vpc.dph.id
  ingress {
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }
}

resource "aws_db_instance" "postgres" {
  identifier              = "dph-${var.environment}-postgres"
  engine                  = "postgres"
  engine_version          = "16.4"
  instance_class          = var.environment == "production" ? "db.t4g.medium" : "db.t4g.micro"
  allocated_storage       = 50
  max_allocated_storage   = 500
  db_name                 = "dph_core"
  username                = var.db_username
  password                = var.db_password
  db_subnet_group_name    = aws_db_subnet_group.dph.name
  vpc_security_group_ids  = [aws_security_group.db.id]
  storage_encrypted       = true
  kms_key_id              = aws_kms_key.vault.arn
  multi_az                = var.environment == "production"
  publicly_accessible     = false
  backup_retention_period = var.environment == "production" ? 35 : 7
  skip_final_snapshot     = var.environment != "production"
}

# 5. Amazon ElastiCache Redis 7 (TLS enabled, private subnet)
resource "aws_elasticache_subnet_group" "dph" {
  name       = "dph-${var.environment}-redis-subnets"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_security_group" "redis" {
  name   = "dph-${var.environment}-redis-sg"
  vpc_id = aws_vpc.dph.id
  ingress {
    from_port   = 6379
    to_port     = 6379
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }
}

resource "aws_elasticache_replication_group" "redis" {
  replication_group_id       = "dph-${var.environment}-redis"
  description                = "DPH Redis cache, rate-limiter, and Celery broker"
  node_type                  = "cache.t4g.micro"
  num_cache_clusters         = var.environment == "production" ? 2 : 1
  engine_version             = "7.1"
  port                       = 6379
  subnet_group_name          = aws_elasticache_subnet_group.dph.name
  security_group_ids         = [aws_security_group.redis.id]
  transit_encryption_enabled = true
  at_rest_encryption_enabled = true
}

# 6. ECS Fargate Cluster & Secrets Manager Placeholder
resource "aws_ecs_cluster" "dph" {
  name = "dph-cluster"
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_secretsmanager_secret" "app_env" {
  name       = "dph/${var.environment}/app-config"
  kms_key_id = aws_kms_key.vault.arn
}
