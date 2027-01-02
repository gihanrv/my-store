output "vpc_id" {
  value = module.network.vpc_id
}

output "frontend_bucket" {
  value = module.storage.frontend_bucket_id
}

output "invoices_bucket" {
  value = module.storage.invoices_bucket_id
}

output "cognito_user_pool_id" {
  value = module.cognito.user_pool_id
}

output "cognito_spa_client_id" {
  value = module.cognito.spa_client_id
}

output "invoice_queue_url" {
  value = module.messaging.invoice_queue_url
}

output "github_deploy_role_arn" {
  value = module.github_oidc.deploy_role_arn
}

output "api_endpoint" {
  value = try(module.apigateway[0].api_endpoint, null)
}
