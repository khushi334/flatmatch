#!/usr/bin/env python3
"""Local Lambda handler smoke test using sample API Gateway HTTP API v2 events."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "src"))

from handlers import health, matches, profiles, seed  # noqa: E402
from tests.test_handlers import InMemoryRepo  # noqa: E402


def main() -> None:
    os.environ["DEMO_MODE"] = "true"
    repo = InMemoryRepo()

    print("1) GET /health")
    print(json.dumps(health.lambda_handler({}, None), indent=2))

    print("\n2) POST /seed")
    seed_resp = seed.lambda_handler({}, None, repo=repo)
    print(f"Status: {seed_resp['statusCode']} -> {seed_resp['body'][:140]}...")

    print("\n3) POST /profiles")
    new_user = {
        "user_id": "local-test-user",
        "display_name": "Siddharth Rao",
        "age": 26,
        "city": "Bengaluru",
        "area": "Indiranagar",
        "budget_min": 14000,
        "budget_max": 22000,
        "move_in_timeframe": "within_1_month",
        "gender": "male",
        "gender_preference": "any",
        "sleep_hour": 0,
        "wake_hour": 8,
        "light_sleeper": False,
        "cleanliness_level": 4,
        "cleaning_habit": "few_times_a_week",
        "work_mode": "hybrid",
        "work_start_hour": 10,
        "work_end_hour": 19,
        "diet": "eggetarian",
        "strict_veg_kitchen": False,
        "smoking": "never",
        "ok_with_smoker": False,
        "drinking": "social",
        "ok_with_drinking": True,
        "guests_frequency": "sometimes",
        "noise_level": 3,
        "social_style": "balanced",
        "pets": "ok",
        "shares_groceries": True,
        "bio": "Local test user profile.",
    }
    create_resp = profiles.lambda_handler(
        {"requestContext": {"http": {"method": "POST"}}, "body": json.dumps(new_user)},
        None,
        repo=repo,
    )
    print(f"Status: {create_resp['statusCode']}")

    print("\n4) GET /matches/local-test-user?limit=3")
    match_resp = matches.lambda_handler(
        {
            "rawPath": "/matches/local-test-user",
            "pathParameters": {"user_id": "local-test-user"},
            "queryStringParameters": {"limit": "3"},
        },
        None,
        repo=repo,
    )
    match_body = json.loads(match_resp["body"])
    for m in match_body["matches"]:
        print(f"  - {m['candidate']['display_name']}: {m['total_score']}/100 | {m['explanation']}")

    print("\n5) GET /compare?a=local-test-user&b=demo-aarav-blr")
    cmp_resp = matches.lambda_handler(
        {
            "rawPath": "/compare",
            "queryStringParameters": {"a": "local-test-user", "b": "demo-aarav-blr"},
        },
        None,
        repo=repo,
    )
    cmp_body = json.loads(cmp_resp["body"])
    print(f"Score: {cmp_body['comparison']['total_score']}/100 | Strengths: {cmp_body['comparison']['strengths']}")


if __name__ == "__main__":
    main()
