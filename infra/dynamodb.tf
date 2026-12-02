resource "aws_dynamodb_table" "profiles" {
  name           = "${local.name_prefix}-profiles"
  billing_mode   = "PROVISIONED"
  read_capacity  = var.profiles_read_capacity
  write_capacity = var.profiles_write_capacity
  hash_key       = "user_id"

  attribute {
    name = "user_id"
    type = "S"
  }

  point_in_time_recovery {
    enabled = false
  }
}

resource "aws_dynamodb_table" "match_cache" {
  name           = "${local.name_prefix}-match-cache"
  billing_mode   = "PROVISIONED"
  read_capacity  = var.cache_read_capacity
  write_capacity = var.cache_write_capacity
  hash_key       = "user_id"

  attribute {
    name = "user_id"
    type = "S"
  }

  ttl {
    attribute_name = "ttl"
    enabled        = true
  }

  point_in_time_recovery {
    enabled = false
  }
}
