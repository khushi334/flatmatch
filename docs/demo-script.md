# FlatMatch — 3-Minute Demo Recording Script

Use this script for a crisp 3-minute walkthrough on a screen recording (works both in Mock Mode locally or live on CloudFront).

## 0:00 – 0:30 | Problem & Landing Page
- **Screen**: Open FlatMatch on `#landing` (point out the clean UI and `Mock mode` or live CloudFront URL).
- **Say**: "Finding a flatmate on chat groups usually fails because people only filter by rent and location, then clash over sleep schedules, cleanliness, or kitchen rules. FlatMatch solves that with an explainable 0–100 compatibility engine built on AWS serverless."
- **Action**: Highlight the three feature cards (*Smart matching*, *Explainable scores*, *Privacy-first*) and click **Try demo personas**.

## 0:30 – 1:15 | Instant Persona & Explainable Results
- **Screen**: Demo drawer opens -> select **Night-owl Software Engineer** (Karthik in Bengaluru).
- **Say**: "Instead of a black-box score, FlatMatch first applies hard dealbreakers—like strict vegetarian kitchens, smoking, pets, city, and budget overlap—and then scores eight weighted lifestyle categories."
- **Action**: On `#results`, point out the animated circular score rings (`100/100`, `88/100`, `79/100`). Click **Why this match?** on the top card to show the plain-English summary and the 8 category progress bars.

## 1:15 – 2:00 | Side-by-Side Comparison & Radar Chart
- **Screen**: Click **Compare side-by-side** on a match card to open `#compare`.
- **Say**: "When you're deciding between two strong candidates, the Compare view renders a pure-SVG radar chart across eight lifestyle dimensions and highlights exact attribute differences in the table."
- **Action**: Switch the second dropdown to another candidate (e.g., Kabir or Vikramaditya) and point out how the polygon and highlighted rows update.

## 2:00 – 2:40 | 5-Step Questionnaire Wizard & Dark Mode
- **Screen**: Navigate to **Profile** (`#profile`).
- **Say**: "For new users, a 5-step accessible wizard collects only essential lifestyle preferences—sleep on a 24-hour circular clock, cleanliness, work mode, diet, and social habits—with inline validation and a 300-character bio."
- **Action**: Step through quickly, toggle **Dark** mode in the header, and submit to generate fresh matches.

## 2:40 – 3:00 | Architecture & Cost Guardrails Wrap-up
- **Screen**: Show `infra/` or the architecture Mermaid diagram in `README.md`.
- **Say**: "Under the hood, everything runs on Terraform-managed AWS Lambda, HTTP API Gateway with throttling, Provisioned DynamoDB within 5 RCU/WCU, private S3 + CloudFront OAC, 7-day CloudWatch logs, optional Bedrock explanations, and an AWS Budgets alert—staying comfortably inside the AWS Free Tier."
