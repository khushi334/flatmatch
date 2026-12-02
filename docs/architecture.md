# FlatMatch Architecture

## Overview

FlatMatch uses a 100% serverless, pay-per-request / always-free-friendly AWS architecture designed to stay within AWS Free Tier guardrails with zero idle compute or NAT Gateway charges.

```mermaid
flowchart LR
    User["User Browser"] -->|HTTPS| CF["CloudFront (OAC)"]
    CF -->|SigV4 Private Origin| S3["Private S3 Bucket (AES-256)"]
    User -->|HTTPS JSON + Optional JWT| APIGW["API Gateway HTTP API\n(10 rps / 20 burst)"]
    APIGW -->|Optional JWT Authorizer| Cognito["Amazon Cognito\n(AUTH_ENABLED=true)"]
    APIGW --> L_Health["Lambda: health\n(256 MB, 10s)"]
    APIGW --> L_Profiles["Lambda: profiles\n(256 MB, 10s)"]
    APIGW --> L_Matches["Lambda: matches\n(256 MB, 10s)"]
    APIGW --> L_Seed["Lambda: seed\n(DEMO_MODE gated)"]

    L_Profiles -->|GetItem/PutItem/UpdateItem| DDB_P["DynamoDB: Profiles\n(PROVISIONED 3 RCU / 2 WCU)"]
    L_Seed -->|BatchWriteItem| DDB_P
    L_Matches -->|GetItem/Scan| DDB_P
    L_Matches -->|GetItem/PutItem + TTL| DDB_C["DynamoDB: MatchCache\n(PROVISIONED 2 RCU / 2 WCU)"]
    L_Matches -.->|USE_BEDROCK=true\nTop 3 only| Bedrock["Amazon Bedrock\nConverse API"]

    L_Health --> CW["CloudWatch Logs (7-day TTL)"]
    L_Profiles --> CW
    L_Matches --> CW
    L_Seed --> CW
    Budgets["AWS Budgets ($5 Alert)"] -.->|Monthly Cost Alert| User
```

## Key Architectural Principles

1. **Zero-VPC Serverless**: Lambdas run outside a VPC so no NAT Gateway or ENI overhead is incurred while still communicating securely over AWS TLS endpoints.
2. **Per-Function Least-Privilege IAM**:
   - `health`: CloudWatch Logs only.
   - `profiles`: `GetItem`, `PutItem`, `UpdateItem` on `Profiles` ARN only.
   - `matches`: `GetItem`, `Scan` on `Profiles` ARN; `GetItem`, `PutItem` on `MatchCache` ARN; conditional `bedrock:InvokeModel` on configured model ARN only.
   - `seed`: `BatchWriteItem`, `PutItem` on `Profiles` ARN only, disabled unless `DEMO_MODE=true`.
3. **Pure-Python Matching Core**: `backend/src/matching/engine.py` has zero `boto3` imports, enabling sub-second local unit testing and exact parity with the frontend's offline Mock Mode (`frontend/js/matching.js`).
4. **Privacy-by-Design**: Structured logs scrub any `bio`, `authorization`, or secret keys; Cognito auth mode redacts exact budgets and hides unmatched bios from peers.
