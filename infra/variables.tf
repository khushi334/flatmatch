variable "region" {
  description = "AWS region for all resources."
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Project prefix for naming AWS resources."
  type        = string
  default     = "flatmatch"
}

variable "environment" {
  description = "Deployment environment (e.g. dev, demo, prod)."
  type        = string
  default     = "dev"
}

variable "dev_mode" {
  description = "When true, allows localhost origins in API Gateway CORS."
  type        = bool
  default     = false
}

variable "demo_mode" {
  description = "When true, enables the POST /seed demo endpoint."
  type        = bool
  default     = false
}

variable "use_bedrock" {
  description = "When true, generates natural-language explanations for top 3 matches using Amazon Bedrock."
  type        = bool
  default     = false
}

variable "bedrock_model_id" {
  description = "Bedrock foundation model or inference profile ID enabled in your AWS account/region."
  type        = string
  default     = "amazon.nova-micro-v1:0"
}

variable "enable_auth" {
  description = "When true, provisions Amazon Cognito and enforces JWT auth on API routes."
  type        = bool
  default     = false
}

variable "profiles_read_capacity" {
  description = "Provisioned RCU for Profiles table (keep total RCU across tables <= 5)."
  type        = number
  default     = 3
}

variable "profiles_write_capacity" {
  description = "Provisioned WCU for Profiles table (keep total WCU across tables <= 5)."
  type        = number
  default     = 2
}

variable "cache_read_capacity" {
  description = "Provisioned RCU for MatchCache table (keep total RCU across tables <= 5)."
  type        = number
  default     = 2
}

variable "cache_write_capacity" {
  description = "Provisioned WCU for MatchCache table (keep total WCU across tables <= 5)."
  type        = number
  default     = 2
}

variable "cloudfront_price_class" {
  description = "CloudFront price class (PriceClass_200 includes India edge locations)."
  type        = string
  default     = "PriceClass_200"
}

variable "enable_cloudfront" {
  description = "When true, provisions CloudFront OAC distribution. Set false temporarily if AWS requires account verification for CloudFront."
  type        = bool
  default     = true
}

variable "budget_limit_usd" {
  description = "Monthly AWS cost budget alert threshold in USD."
  type        = string
  default     = "5"
}

variable "budget_alert_email" {
  description = "Email address for AWS Budgets cost alerts. Leave empty to skip email subscription."
  type        = string
  default     = ""
}
