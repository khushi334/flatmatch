resource "aws_cognito_user_pool" "main" {
  count = var.enable_auth ? 1 : 0

  name                     = "${local.name_prefix}-users"
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]

  password_policy {
    minimum_length    = 8
    require_lowercase = true
    require_numbers   = true
    require_symbols   = false
    require_uppercase = true
  }

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }
}

resource "aws_cognito_user_pool_domain" "main" {
  count = var.enable_auth ? 1 : 0

  domain       = "${local.name_prefix}-${random_id.bucket_suffix.hex}"
  user_pool_id = aws_cognito_user_pool.main[0].id
}

locals {
  cf_callbacks = var.enable_cloudfront ? [
    "https://${aws_cloudfront_distribution.frontend[0].domain_name}/",
    "https://${aws_cloudfront_distribution.frontend[0].domain_name}/index.html",
  ] : []
  dev_callbacks = var.dev_mode ? [
    "http://localhost:8000/",
    "http://localhost:8000/index.html",
  ] : []
  cognito_callback_urls = concat(local.cf_callbacks, local.dev_callbacks)
}

resource "aws_cognito_user_pool_client" "web" {
  count = var.enable_auth ? 1 : 0

  name                                 = "${local.name_prefix}-web-client"
  user_pool_id                         = aws_cognito_user_pool.main[0].id
  generate_secret                      = false
  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["email", "openid", "profile"]
  supported_identity_providers         = ["COGNITO"]
  callback_urls                        = local.cognito_callback_urls
  logout_urls                          = local.cognito_callback_urls
}

resource "aws_apigatewayv2_authorizer" "cognito_jwt" {
  count = var.enable_auth ? 1 : 0

  api_id           = aws_apigatewayv2_api.http_api.id
  authorizer_type  = "JWT"
  identity_sources = ["$request.header.Authorization"]
  name             = "${local.name_prefix}-cognito-jwt"

  jwt_configuration {
    audience = [aws_cognito_user_pool_client.web[0].id]
    issuer   = "https://${aws_cognito_user_pool.main[0].endpoint}"
  }
}
