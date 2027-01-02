locals {
  name_prefix = "${var.project_name}-${var.environment}"
  tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

module "network" {
  source      = "../../modules/network"
  name_prefix = local.name_prefix
  aws_region  = var.aws_region
  tags        = local.tags
}

module "storage" {
  source               = "../../modules/storage"
  frontend_bucket_name = "${local.name_prefix}-frontend"
  invoices_bucket_name = "${local.name_prefix}-invoices"
  tags                 = local.tags
}

module "cognito" {
  source                = "../../modules/cognito"
  name_prefix           = local.name_prefix
  aws_region            = var.aws_region
  cognito_domain_prefix = "${local.name_prefix}-auth"
  callback_urls         = var.app_callback_urls
  logout_urls           = var.app_logout_urls
  tags                  = local.tags
}

module "messaging" {
  source      = "../../modules/messaging"
  name_prefix = local.name_prefix
  tags        = local.tags
}

module "aurora" {
  source              = "../../modules/aurora"
  name_prefix         = local.name_prefix
  subnet_ids          = module.network.private_subnet_ids
  security_group_id   = module.network.aurora_security_group_id
  min_acu             = var.aurora_min_acu
  max_acu             = var.aurora_max_acu
  skip_final_snapshot = true
  deletion_protection = false
  tags                = local.tags
}

module "github_oidc" {
  source      = "../../modules/github_oidc"
  name_prefix = local.name_prefix
  github_org  = var.github_org
  github_repo = var.github_repo
  tags        = local.tags
}

module "lambda_api" {
  count  = var.enable_compute ? 1 : 0
  source = "../../modules/lambda_api"

  name_prefix  = local.name_prefix
  package_path = var.api_package_path
  subnet_ids   = module.network.private_subnet_ids
  security_group_ids = [
    module.network.lambda_security_group_id,
  ]
  environment_variables = {
    ENVIRONMENT           = var.environment
    AUTH_MODE             = "cognito"
    STORAGE_MODE          = "s3"
    EMAIL_MODE            = "ses"
    QUEUE_MODE            = "sqs"
    COGNITO_REGION        = var.aws_region
    COGNITO_USER_POOL_ID  = module.cognito.user_pool_id
    COGNITO_APP_CLIENT_ID = module.cognito.spa_client_id
  }
  tags = local.tags
}

module "lambda_worker" {
  count  = var.enable_compute ? 1 : 0
  source = "../../modules/lambda_worker"

  name_prefix  = local.name_prefix
  package_path = var.worker_package_path != "" ? var.worker_package_path : var.api_package_path
  queue_arn    = module.messaging.invoice_queue_arn
  subnet_ids   = module.network.private_subnet_ids
  security_group_ids = [
    module.network.lambda_security_group_id,
  ]
  environment_variables = {
    ENVIRONMENT  = var.environment
    STORAGE_MODE = "s3"
    EMAIL_MODE   = "ses"
    QUEUE_MODE   = "sqs"
  }
  tags = local.tags
}

module "apigateway" {
  count  = var.enable_compute ? 1 : 0
  source = "../../modules/apigateway"

  name_prefix           = local.name_prefix
  cognito_issuer        = module.cognito.issuer
  cognito_app_client_id = module.cognito.spa_client_id
  lambda_invoke_arn     = module.lambda_api[0].invoke_arn
  lambda_function_name  = module.lambda_api[0].function_name
  cors_allow_origins    = var.cors_allow_origins
  tags                  = local.tags
}
