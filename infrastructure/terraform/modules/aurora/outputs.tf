output "cluster_endpoint" {
  value = aws_rds_cluster.this.endpoint
}

output "cluster_arn" {
  value = aws_rds_cluster.this.arn
}

output "secret_arn" {
  value = aws_secretsmanager_secret.db.arn
}

output "database_name" {
  value = var.database_name
}
