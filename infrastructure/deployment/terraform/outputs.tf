output "vpc_id" {
  value = aws_vpc.dph.id
}

output "private_vault_bucket" {
  value = aws_s3_bucket.private_vault.bucket
}

output "rds_endpoint" {
  value = aws_db_instance.postgres.endpoint
}

output "redis_primary_endpoint" {
  value = aws_elasticache_replication_group.redis.primary_endpoint_address
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.dph.name
}

output "ecr_repository_urls" {
  value = { for k, r in aws_ecr_repository.services : k => r.repository_url }
}
