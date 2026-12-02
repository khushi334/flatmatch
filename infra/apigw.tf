locals {
  cf_origin = var.enable_cloudfront ? ["https://${aws_cloudfront_distribution.frontend[0].domain_name}"] : []
  dev_origins = var.dev_mode ? [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:3000",
  ] : []
  cors_origins = concat(local.cf_origin, local.dev_origins)
}

resource "aws_apigatewayv2_api" "http_api" {
  name          = "${local.name_prefix}-api"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = local.cors_origins
    allow_methods = ["GET", "POST", "OPTIONS"]
    allow_headers = ["Content-Type", "Authorization"]
    max_age       = 300
  }
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.http_api.id
  name        = "$default"
  auto_deploy = true

  default_route_settings {
    throttling_rate_limit  = 10
    throttling_burst_limit = 20
  }
}

# --- Integrations ---
resource "aws_apigatewayv2_integration" "health" {
  api_id                 = aws_apigatewayv2_api.http_api.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.health.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_integration" "profiles" {
  api_id                 = aws_apigatewayv2_api.http_api.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.profiles.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_integration" "matches" {
  api_id                 = aws_apigatewayv2_api.http_api.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.matches.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_integration" "seed" {
  api_id                 = aws_apigatewayv2_api.http_api.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.seed.invoke_arn
  payload_format_version = "2.0"
}

# --- Routes ---
resource "aws_apigatewayv2_route" "health" {
  api_id    = aws_apigatewayv2_api.http_api.id
  route_key = "GET /health"
  target    = "integrations/${aws_apigatewayv2_integration.health.id}"
}

resource "aws_apigatewayv2_route" "create_profile" {
  api_id             = aws_apigatewayv2_api.http_api.id
  route_key          = "POST /profiles"
  target             = "integrations/${aws_apigatewayv2_integration.profiles.id}"
  authorization_type = var.enable_auth ? "JWT" : "NONE"
  authorizer_id      = var.enable_auth ? aws_apigatewayv2_authorizer.cognito_jwt[0].id : null
}

resource "aws_apigatewayv2_route" "get_profile" {
  api_id             = aws_apigatewayv2_api.http_api.id
  route_key          = "GET /profiles/{user_id}"
  target             = "integrations/${aws_apigatewayv2_integration.profiles.id}"
  authorization_type = var.enable_auth ? "JWT" : "NONE"
  authorizer_id      = var.enable_auth ? aws_apigatewayv2_authorizer.cognito_jwt[0].id : null
}

resource "aws_apigatewayv2_route" "get_matches" {
  api_id             = aws_apigatewayv2_api.http_api.id
  route_key          = "GET /matches/{user_id}"
  target             = "integrations/${aws_apigatewayv2_integration.matches.id}"
  authorization_type = var.enable_auth ? "JWT" : "NONE"
  authorizer_id      = var.enable_auth ? aws_apigatewayv2_authorizer.cognito_jwt[0].id : null
}

resource "aws_apigatewayv2_route" "compare" {
  api_id             = aws_apigatewayv2_api.http_api.id
  route_key          = "GET /compare"
  target             = "integrations/${aws_apigatewayv2_integration.matches.id}"
  authorization_type = var.enable_auth ? "JWT" : "NONE"
  authorizer_id      = var.enable_auth ? aws_apigatewayv2_authorizer.cognito_jwt[0].id : null
}

resource "aws_apigatewayv2_route" "seed" {
  api_id    = aws_apigatewayv2_api.http_api.id
  route_key = "POST /seed"
  target    = "integrations/${aws_apigatewayv2_integration.seed.id}"
}

# --- Lambda Invoke Permissions ---
resource "aws_lambda_permission" "apigw_health" {
  statement_id  = "AllowAPIGatewayHealth"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.health.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.http_api.execution_arn}/*/*"
}

resource "aws_lambda_permission" "apigw_profiles" {
  statement_id  = "AllowAPIGatewayProfiles"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.profiles.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.http_api.execution_arn}/*/*"
}

resource "aws_lambda_permission" "apigw_matches" {
  statement_id  = "AllowAPIGatewayMatches"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.matches.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.http_api.execution_arn}/*/*"
}

resource "aws_lambda_permission" "apigw_seed" {
  statement_id  = "AllowAPIGatewaySeed"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.seed.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.http_api.execution_arn}/*/*"
}
