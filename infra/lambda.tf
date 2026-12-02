data "archive_file" "backend_package" {
  type        = "zip"
  source_dir  = "${path.module}/../backend/src"
  output_path = "${path.module}/../backend/dist/flatmatch_backend.zip"
  excludes    = ["**/__pycache__/**", "**/*.pyc"]
}

locals {
  common_lambda_env = {
    ENVIRONMENT       = var.environment
    LOG_LEVEL         = "INFO"
    PROFILES_TABLE    = aws_dynamodb_table.profiles.name
    MATCH_CACHE_TABLE = aws_dynamodb_table.match_cache.name
    USE_BEDROCK       = tostring(var.use_bedrock)
    BEDROCK_MODEL_ID  = var.bedrock_model_id
    AUTH_ENABLED      = tostring(var.enable_auth)
    DEMO_MODE         = tostring(var.demo_mode)
  }
}

resource "aws_cloudwatch_log_group" "health" {
  name              = "/aws/lambda/${local.name_prefix}-health"
  retention_in_days = 7
}

resource "aws_cloudwatch_log_group" "profiles" {
  name              = "/aws/lambda/${local.name_prefix}-profiles"
  retention_in_days = 7
}

resource "aws_cloudwatch_log_group" "matches" {
  name              = "/aws/lambda/${local.name_prefix}-matches"
  retention_in_days = 7
}

resource "aws_cloudwatch_log_group" "seed" {
  name              = "/aws/lambda/${local.name_prefix}-seed"
  retention_in_days = 7
}

resource "aws_lambda_function" "health" {
  function_name    = "${local.name_prefix}-health"
  role             = aws_iam_role.health_lambda.arn
  runtime          = "python3.12"
  handler          = "handlers.health.lambda_handler"
  filename         = data.archive_file.backend_package.output_path
  source_code_hash = data.archive_file.backend_package.output_base64sha256
  memory_size      = 256
  timeout          = 10

  environment {
    variables = local.common_lambda_env
  }

  depends_on = [aws_cloudwatch_log_group.health, aws_iam_role_policy.health_policy]
}

resource "aws_lambda_function" "profiles" {
  function_name    = "${local.name_prefix}-profiles"
  role             = aws_iam_role.profiles_lambda.arn
  runtime          = "python3.12"
  handler          = "handlers.profiles.lambda_handler"
  filename         = data.archive_file.backend_package.output_path
  source_code_hash = data.archive_file.backend_package.output_base64sha256
  memory_size      = 256
  timeout          = 10

  environment {
    variables = local.common_lambda_env
  }

  depends_on = [aws_cloudwatch_log_group.profiles, aws_iam_role_policy.profiles_policy]
}

resource "aws_lambda_function" "matches" {
  function_name    = "${local.name_prefix}-matches"
  role             = aws_iam_role.matches_lambda.arn
  runtime          = "python3.12"
  handler          = "handlers.matches.lambda_handler"
  filename         = data.archive_file.backend_package.output_path
  source_code_hash = data.archive_file.backend_package.output_base64sha256
  memory_size      = 256
  timeout          = 10

  environment {
    variables = local.common_lambda_env
  }

  depends_on = [aws_cloudwatch_log_group.matches, aws_iam_role_policy.matches_policy]
}

resource "aws_lambda_function" "seed" {
  function_name    = "${local.name_prefix}-seed"
  role             = aws_iam_role.seed_lambda.arn
  runtime          = "python3.12"
  handler          = "handlers.seed.lambda_handler"
  filename         = data.archive_file.backend_package.output_path
  source_code_hash = data.archive_file.backend_package.output_base64sha256
  memory_size      = 256
  timeout          = 10

  environment {
    variables = local.common_lambda_env
  }

  depends_on = [aws_cloudwatch_log_group.seed, aws_iam_role_policy.seed_policy]
}
