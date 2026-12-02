# FlatMatch — Explainable Serverless Roommate Compatibility Matcher

FlatMatch helps roommates find compatible flatmates based on daily habits—sleep schedules, cleanliness, work-from-home rhythms, diet, noise tolerance, social energy, and budget—producing a **transparent 0–100 score**, per-category breakdown, top strengths, watch-outs, and plain-English explanations.

It runs **100% locally in Mock Mode** with zero cloud setup, and deploys cleanly to **AWS Serverless** using **Terraform** inside free-tier cost guardrails.

---

## Architecture

![FlatMatch AWS Serverless Cloud Architecture](docs/screenshots/cloud-architecture.png)

```mermaid
flowchart LR
    User["User Browser"] -->|HTTPS| CF["CloudFront + OAC"]
    CF -->|SigV4 Private Origin| S3["Private S3 Bucket (AES-256)"]
    User -->|HTTPS JSON + Optional JWT| APIGW["API Gateway HTTP API\n(10 rps / 20 burst)"]
    APIGW -->|Optional JWT Authorizer| Cognito["Amazon Cognito\n(enable_auth=true)"]
    APIGW --> L_Health["Lambda: health"]
    APIGW --> L_Profiles["Lambda: profiles"]
    APIGW --> L_Matches["Lambda: matches"]
    APIGW --> L_Seed["Lambda: seed (DEMO_MODE)"]

    L_Profiles --> DDB_P["DynamoDB: Profiles\n(PROVISIONED 3 RCU / 2 WCU)"]
    L_Seed --> DDB_P
    L_Matches --> DDB_P
    L_Matches --> DDB_C["DynamoDB: MatchCache\n(PROVISIONED 2 RCU / 2 WCU + TTL)"]
    L_Matches -.->|USE_BEDROCK=true\nTop 3 only| Bedrock["Amazon Bedrock\nConverse API"]

    L_Health & L_Profiles & L_Matches & L_Seed --> CW["CloudWatch Logs (7-day retention)"]
    Budgets["AWS Budgets ($5 Alert)"] -.->|Monthly Alert| User
```

See [docs/architecture.md](docs/architecture.md) for deeper IAM and data-flow details.

---

## Screenshots

| Landing Page | 5-Step Profile Wizard |
|---|---|
| ![Landing Page](docs/screenshots/01_landing_light.png) | ![Profile Wizard](docs/screenshots/02_wizard_step4.png) |

| Explainable Match Cards | Side-by-Side Radar & Table |
|---|---|
| ![Match Results](docs/screenshots/03_results_expanded.png) | ![Compare View](docs/screenshots/04_compare_radar.png) |

| AWS Cloud + Cognito Login UI |
|---|
| ![AWS Cloud + Cognito Login](docs/screenshots/05_cloud_auth_landing.png) |

---

## Features

- **5-Step Accessible Profile Wizard**: Basics, Routine, Lifestyle, Social, and Review with inline validation, 1–5 sliders, 24-hour time selectors, ARIA toggle switches, live 300-character bio counter, and in-memory progress.
- **Dealbreaker-First Matching Engine**: Symmetric pure-Python engine (`backend/src/matching/engine.py`) with 42 automated tests and an identical JavaScript port (`frontend/js/matching.js`) for offline Mock Mode.
- **Explainable Score Cards**: Animated circular 0–100 score ring, top 3 strengths, top 3 friction points, expandable 8-category breakdown, and plain-English summaries.
- **Side-by-Side Comparison**: Pure-SVG 8-axis radar chart plus attribute table highlighting differences.
- **Demo Mode Drawer**: Instant 25 realistic Indian demo profiles (`Bengaluru`, `Mumbai`, `Pune`, `Hyderabad`) and 3 one-click personas.
- **Optional GenAI Polish (`USE_BEDROCK`)**: Generates natural-language summaries for only the top 3 matches via Bedrock Converse API and caches them in DynamoDB `MatchCache` with a 24-hour TTL.
- **Optional Auth (`enable_auth`)**: Amazon Cognito Hosted UI (PKCE) + API Gateway JWT Authorizer enforcing profile ownership and redacting peer budgets/unmatched bios.
- **Light & Dark Themes**: Responsive layout tested across desktop and mobile viewports.

---

## Matching Algorithm & Example Calculation

### Step 1 — Symmetric Hard Dealbreakers
A candidate is immediately excluded if **either** person's boundary is violated:
1. **City** differs (case-insensitive normalized comparison).
2. **Monthly rent budgets** do not overlap (`max(minA, minB) > min(maxA, maxB)`).
3. **Gender preference** (`same`) conflicts with the other's declared gender (never inferred).
4. **Strict vegetarian-only kitchen** (`strict_veg_kitchen = true`) paired with `eggetarian` or `non_vegetarian`.
5. **Smoking** (`sometimes` / `regularly`) paired with `ok_with_smoker = false`.
6. **Drinking at home** (`social` / `regularly`) paired with `ok_with_drinking = false`.
7. **Pets** (`have`) paired with `pets = not_ok`.

### Step 2 — Weighted Soft Scoring (`DEFAULT_WEIGHTS` = 100)

| Category | Weight | Scoring Rule (each normalized `0.0 – 1.0`, symmetric) |
|---|---:|---|
| Sleep schedule | 20 | Circular 24h diff: `<=1h -> 1.0`, linear drop to `0.0` at `>=5h`; `-0.20` penalty if a light sleeper is paired with someone sleeping `>=2h` later |
| Cleanliness | 20 | `0.65 * (1 - (|lvlA - lvlB|/4)^1.5) + 0.35 * (1 - (|habA - habB|/3)^1.5)` (convex penalty on large gaps) |
| Work schedule | 10 | WFH + Office/Student = `1.0` (complementary); both Office/Student = `0.90–0.95`; both WFH = `0.72` (shared-space pressure) |
| Diet | 10 | Same diet = `1.0`; Veg+Vegan = `0.85`; Egg+Non-Veg = `0.75`; Veg+Egg = `0.70`; Veg+Non-Veg = `0.50`; Vegan+Non-Veg = `0.40` |
| Noise & guests | 15 | `0.55 * noise_similarity + 0.45 * guest_frequency_similarity` |
| Social style | 10 | Same = `1.0`; Balanced + Introvert/Extrovert = `0.85`; Introvert + Extrovert = `0.55` |
| Budget overlap | 10 | Jaccard ratio `overlap / union` (`1.0` if identical point range, `0.25` if touching at boundary) |
| Move-in timeframe | 5 | Both flexible = `1.0`; one flexible = `0.90`; otherwise `1.0 - 0.35 * step_distance` |

### Worked Numerical Example
Suppose **Aarav** (`sleep=1 AM`, `clean=4/few_times_a_week`, `hybrid`, `eggetarian`, `noise=3/sometimes`, `balanced`, `₹14k–22k`, `within_1_month`) is compared with **Meera** (`sleep=12 AM`, `clean=4/few_times_a_week`, `office`, `eggetarian`, `noise=3/sometimes`, `balanced`, `₹16k–25k`, `1_to_3_months`, `Bengaluru`, `pets=have` vs Aarav `pets=ok`):
- **Hard filters**: All 7 pass (same city `Bengaluru`, budgets overlap `₹16k–22k`, `pets=have` vs `ok`, etc.).
- **Sleep (`20`)**: Circular diff between `01:00` and `00:00` is `1h` -> `1.00 * 20 = 20.0` pts.
- **Cleanliness (`20`)**: Exact match -> `1.00 * 20 = 20.0` pts.
- **Work (`10`)**: `hybrid` + `office` -> `0.90 * 10 = 9.0` pts.
- **Diet (`10`)**: Both `eggetarian` -> `1.00 * 10 = 10.0` pts.
- **Noise & guests (`15`)**: Exact match -> `1.00 * 15 = 15.0` pts.
- **Social (`10`)**: Both `balanced` -> `1.00 * 10 = 10.0` pts.
- **Budget (`10`)**: Overlap `22k - 16k = 6k`, Union `25k - 14k = 11k` -> `6/11 = 0.5455 * 10 = 5.45` pts.
- **Move-in (`5`)**: `within_1_month` vs `1_to_3_months` (`diff=1`) -> `0.65 * 5 = 3.25` pts.
- **Total**: `20 + 20 + 9 + 10 + 15 + 10 + 5.45 + 3.25 = 92.7` -> **`93 / 100`**.

---

## Design Decisions

- **Why Serverless?** Student/portfolio workloads have spiky, low-volume traffic. Lambda + HTTP API + Provisioned DynamoDB (`<= 5` RCU/WCU) + S3/CloudFront incurs `$0.00` idle cost with zero NAT Gateway or EC2/RDS management.
- **Why Rule-Based Scoring First?** Roommate compatibility requires predictable, symmetric, auditable behavior. Hard filters guarantee dealbreakers are never "averaged away" by high scores elsewhere, and category weights let users see *why* a score is `88` vs `69`.
- **Why AI Only for Explanations?** Calling an LLM to rank every candidate is slow, expensive, non-deterministic, and risks hallucinating compatibility. Instead, Bedrock Converse is used strictly as an optional prose layer for the top 3 already-scored matches, fed only structured scores and rule-derived facts, and cached with a DynamoDB TTL.

---

## Local Quickstart (No AWS Required)

### 1. Run the Frontend in Mock Mode
```bash
cd flatmatch/frontend
cp config.example.js config.js   # On Windows PowerShell: Copy-Item config.example.js config.js
python -m http.server 8000
```
Open `http://localhost:8000` — the **Mock mode** badge appears automatically when `API_BASE_URL` in `frontend/config.js` is blank.

### 2. Run Backend Tests, Linter & Handler Smoke Test
```bash
cd flatmatch/backend
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -v
ruff check src tests
python tests/local_invoke.py
```

---

## Step-by-Step AWS Deployment

### Prerequisites
- [Terraform >= 1.5](https://developer.hashicorp.com/terraform/downloads)
- [AWS CLI v2](https://aws.amazon.com/cli/) configured with your IAM user/profile (`aws configure`)
- Python 3.12+ and Bash (Git Bash / WSL on Windows, or native on Linux/macOS)

### Step 1: Package the Lambda Bundle
```bash
cd flatmatch
bash scripts/package_lambda.sh
# Or cross-platform: python scripts/package_lambda.py
```

### Step 2: Configure Terraform Variables
Create `infra/terraform.tfvars` (git-ignored) to customize optional flags and your budget alert email:
```hcl
region             = "ap-south-1"
environment        = "dev"
demo_mode          = true # Enable POST /seed while loading sample profiles; set false afterward
dev_mode           = false
use_bedrock        = false
bedrock_model_id   = "amazon.nova-micro-v1:0"
enable_auth        = false
budget_limit_usd   = "5"
budget_alert_email = "you@example.com"
```

> **Note on Amazon Bedrock (`use_bedrock = true`)**: Model availability differs by AWS region and account. Before enabling `use_bedrock = true`, open the **Amazon Bedrock Console** in your target region (`ap-south-1`), go to **Model access**, verify which text model (such as `amazon.nova-micro-v1:0` or an Anthropic/Meta model) is enabled on your account, and pass its exact model/inference-profile ID to `bedrock_model_id`.

### Step 3: Initialize, Plan & Apply Terraform
```bash
cd infra
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

### Step 4: Deploy Frontend to S3 + CloudFront
```bash
cd ..
bash scripts/deploy_frontend.sh
```
This script reads `terraform output`, generates `frontend/config.js`, syncs files to the private S3 bucket, invalidates CloudFront, and prints your live `https://*.cloudfront.net` URL.

### Step 5: Seed the 25 Fictional Demo Profiles
```bash
API_URL=$(terraform -chdir=infra output -raw api_base_url)
python scripts/seed_data.py --api-url "$API_URL"
```
*(Optional hardening)*: After seeding, set `demo_mode = false` in `infra/terraform.tfvars` and re-run `terraform apply` so `POST /seed` stays locked down.

---

## Cost Notes (AWS Free Tier Guardrails)

| Service | Configuration in Terraform | Why It Stays Free-Tier Friendly |
|---|---|---|
| **DynamoDB** | `PROVISIONED` mode: `Profiles` (3 RCU / 2 WCU), `MatchCache` (2 RCU / 2 WCU) = **5 RCU / 4 WCU total** | AWS Always Free tier covers **25 RCU and 25 WCU** plus 25 GB storage/month. On-demand & Global Tables are not used. |
| **AWS Lambda** | Python 3.12, **256 MB** RAM, **10 s** timeout, 0 provisioned concurrency, no VPC | Always Free tier covers **1M requests and 400,000 GB-seconds/month**. |
| **API Gateway HTTP API** | HTTP API (cheaper than REST API) + default throttling **10 rps / burst 20** | Free tier covers **1M HTTP API requests/month** (12 months); throttling prevents accidental flood charges. |
| **S3 + CloudFront** | Private S3 bucket + CloudFront OAC (`PriceClass_200`) | CloudFront Always Free includes **1 TB data transfer out and 10M HTTP/S requests/month**. |
| **CloudWatch Logs** | Explicit Log Groups with **`retention_in_days = 7`** | Prevents unbounded log storage growth; stays inside 5 GB/month free ingestion/storage. |
| **Amazon Bedrock** | Off by default (`USE_BEDROCK=false`); top 3 matches only, `maxTokens=200`, cached in DynamoDB | Pay-per-token only when explicitly enabled, with repeat views served from `MatchCache`. |
| **Amazon Cognito** | Off by default (`enable_auth=false`) | Always Free up to **10,000 MAUs** on Cognito Essentials/Lite when enabled. |
| **AWS Budgets** | Monthly `COST` budget alert (default **\$5 USD**) | Alerts at 80% actual and 100% forecasted spend (first 2 action-free budgets are free). |

**Excluded high-cost services**: NAT Gateway, RDS/Aurora, EC2, ALB/NLB, ElastiCache, OpenSearch, Kinesis, Secrets Manager, VPC-attached Lambdas, and DynamoDB on-demand/Global Tables are **not used anywhere**.

---

## Security Notes

- **Input validation & XSS**: Every backend field is strictly validated and sanitized (`backend/src/models/profile.py`); all frontend strings are HTML-escaped (`escapeHtml`) before DOM insertion.
- **No leaked bios or secrets**: Structured JSON logs (`logging_util.py`) redact `bio`, `authorization`, `password`, `token`, and `secret` keys.
- **Private S3 + HTTPS**: S3 public access is completely blocked (`block_public_acls`, `block_public_policy`, `ignore_public_acls`, `restrict_public_buckets`), encrypted with AES-256, and accessible only via CloudFront OAC (`redirect-to-https`).
- **Least-privilege IAM**: Each Lambda has its own IAM role scoped to exact table ARNs and exact DynamoDB/CloudWatch actions (no `*` resource wildcards).
- **CORS**: Restricted to the CloudFront domain (`localhost` origins enabled only when `dev_mode = true`).

---

## Teardown

To delete all AWS resources and stop any potential charges:
```bash
cd flatmatch/infra
terraform destroy
```
Because `force_destroy = true` is configured on the frontend S3 bucket, `terraform destroy` empties and removes the bucket cleanly alongside DynamoDB tables, Lambdas, API Gateway, CloudFront, Cognito (if enabled), Log Groups, and the Budget.

---

## Troubleshooting

- **CORS error in browser**: Ensure you visited the exact `https://*.cloudfront.net` URL printed by `terraform output frontend_url`, or set `dev_mode = true` in `terraform.tfvars` if testing against `http://localhost:8000`.
- **`POST /seed` returns 403**: `demo_mode` defaults to `false` for safety. Set `demo_mode = true` temporarily in `terraform.tfvars` and apply, or run `scripts/seed_data.py` which falls back to `POST /profiles`.
- **Bedrock falls back to rule-based text**: Check CloudWatch Logs for `/aws/lambda/flatmatch-dev-matches` (`bedrock_fallback_used` event). Most commonly, model access is not yet enabled for `var.bedrock_model_id` in your region's Bedrock Console.
- **CloudFront shows old frontend**: Run `bash scripts/deploy_frontend.sh` (or `python scripts/deploy_frontend.py`) which triggers a `/*` invalidation, or wait ~1 minute for edge propagation.
- **CloudFront `403 AccessDenied: Your account must be verified`**: New AWS accounts sometimes require a quick one-time verification ticket via AWS Support before creating CloudFront distributions. Submit the verification ticket at the AWS Support console link in the error message, and in the meantime set `enable_cloudfront = false` and `dev_mode = true` in `infra/terraform.tfvars` so API Gateway, Lambda, DynamoDB, and Cognito deploy immediately and can be used locally at `http://localhost:8000`. Once verified, set `enable_cloudfront = true` and re-run `terraform apply`.
