output "api_base_url" {
  description = "Base URL of the deployed API Gateway HTTP API."
  value       = aws_apigatewayv2_stage.default.invoke_url
}

output "cloudfront_domain" {
  description = "CloudFront distribution domain name."
  value       = var.enable_cloudfront ? aws_cloudfront_distribution.frontend[0].domain_name : ""
}

output "frontend_url" {
  description = "HTTPS URL of the FlatMatch frontend."
  value       = var.enable_cloudfront ? "https://${aws_cloudfront_distribution.frontend[0].domain_name}" : "http://localhost:8000"
}

output "cloudfront_distribution_id" {
  description = "CloudFront distribution ID for cache invalidation."
  value       = var.enable_cloudfront ? aws_cloudfront_distribution.frontend[0].id : ""
}

output "frontend_bucket_name" {
  description = "Private S3 bucket name hosting static frontend assets."
  value       = aws_s3_bucket.frontend.id
}

output "profiles_table_name" {
  description = "DynamoDB Profiles table name."
  value       = aws_dynamodb_table.profiles.name
}

output "match_cache_table_name" {
  description = "DynamoDB MatchCache table name."
  value       = aws_dynamodb_table.match_cache.name
}

output "auth_enabled" {
  description = "Whether Cognito authentication is enabled."
  value       = var.enable_auth
}

output "cognito_domain" {
  description = "Cognito Hosted UI domain URL (empty if enable_auth is false)."
  value       = var.enable_auth ? "https://${aws_cognito_user_pool_domain.main[0].domain}.auth.${var.region}.amazoncognito.com" : ""
}

output "cognito_client_id" {
  description = "Cognito App Client ID (empty if enable_auth is false)."
  value       = var.enable_auth ? aws_cognito_user_pool_client.web[0].id : ""
}
