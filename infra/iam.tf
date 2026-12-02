data "aws_iam_policy_document" "lambda_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

# --- Health Lambda Role ---
resource "aws_iam_role" "health_lambda" {
  name               = "${local.name_prefix}-health-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "health_policy" {
  statement {
    effect = "Allow"
    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    resources = ["${aws_cloudwatch_log_group.health.arn}:*"]
  }
}

resource "aws_iam_role_policy" "health_policy" {
  name   = "${local.name_prefix}-health-policy"
  role   = aws_iam_role.health_lambda.id
  policy = data.aws_iam_policy_document.health_policy.json
}

# --- Profiles Lambda Role ---
resource "aws_iam_role" "profiles_lambda" {
  name               = "${local.name_prefix}-profiles-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "profiles_policy" {
  statement {
    effect = "Allow"
    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    resources = ["${aws_cloudwatch_log_group.profiles.arn}:*"]
  }

  statement {
    effect = "Allow"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem",
    ]
    resources = [aws_dynamodb_table.profiles.arn]
  }
}

resource "aws_iam_role_policy" "profiles_policy" {
  name   = "${local.name_prefix}-profiles-policy"
  role   = aws_iam_role.profiles_lambda.id
  policy = data.aws_iam_policy_document.profiles_policy.json
}

# --- Matches & Compare Lambda Role ---
resource "aws_iam_role" "matches_lambda" {
  name               = "${local.name_prefix}-matches-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "matches_policy" {
  statement {
    effect = "Allow"
    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    resources = ["${aws_cloudwatch_log_group.matches.arn}:*"]
  }

  statement {
    effect = "Allow"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:Scan",
    ]
    resources = [aws_dynamodb_table.profiles.arn]
  }

  statement {
    effect = "Allow"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
    ]
    resources = [aws_dynamodb_table.match_cache.arn]
  }

  dynamic "statement" {
    for_each = var.use_bedrock ? [1] : []
    content {
      effect  = "Allow"
      actions = ["bedrock:InvokeModel"]
      resources = [
        "arn:aws:bedrock:${var.region}::foundation-model/${var.bedrock_model_id}",
        "arn:aws:bedrock:${var.region}:${local.account_id}:inference-profile/${var.bedrock_model_id}",
      ]
    }
  }
}

resource "aws_iam_role_policy" "matches_policy" {
  name   = "${local.name_prefix}-matches-policy"
  role   = aws_iam_role.matches_lambda.id
  policy = data.aws_iam_policy_document.matches_policy.json
}

# --- Seed Lambda Role ---
resource "aws_iam_role" "seed_lambda" {
  name               = "${local.name_prefix}-seed-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "seed_policy" {
  statement {
    effect = "Allow"
    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    resources = ["${aws_cloudwatch_log_group.seed.arn}:*"]
  }

  statement {
    effect = "Allow"
    actions = [
      "dynamodb:BatchWriteItem",
      "dynamodb:PutItem",
    ]
    resources = [aws_dynamodb_table.profiles.arn]
  }
}

resource "aws_iam_role_policy" "seed_policy" {
  name   = "${local.name_prefix}-seed-policy"
  role   = aws_iam_role.seed_lambda.id
  policy = data.aws_iam_policy_document.seed_policy.json
}
