#!/usr/bin/env python3
"""Seed 25 realistic, fictional Indian demo profiles into FlatMatch API or DynamoDB.

Usage:
    python scripts/seed_data.py --api-url https://your-api-url
    python scripts/seed_data.py --export-json frontend/js/seed_profiles.json
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))

from models.demo_profiles import DEMO_PROFILES  # noqa: E402


def seed_via_api(api_url: str) -> None:
    base = api_url.rstrip("/")
    req = urllib.request.Request(
        f"{base}/seed",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            print(f"POST /seed -> {resp.status}: {body.get('message', body)}")
            return
    except urllib.error.HTTPError as exc:
        if exc.code != 403:
            raise
        print("POST /seed returned 403 (DEMO_MODE is disabled). Uploading via POST /profiles...")

    for profile in DEMO_PROFILES:
        data = json.dumps(profile).encode("utf-8")
        p_req = urllib.request.Request(
            f"{base}/profiles",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(p_req, timeout=10) as resp:
            print(f"POST /profiles ({profile['user_id']}) -> {resp.status}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed FlatMatch demo profiles.")
    parser.add_argument("--api-url", help="Deployed API Gateway base URL.")
    parser.add_argument("--export-json", help="Write the 25 demo profiles to a JSON file.")
    args = parser.parse_args()

    if args.export_json:
        out_path = Path(args.export_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(DEMO_PROFILES, indent=2), encoding="utf-8")
        print(f"Wrote {len(DEMO_PROFILES)} demo profiles to {out_path}")

    if args.api_url:
        seed_via_api(args.api_url)
    elif not args.export_json:
        print(f"Loaded {len(DEMO_PROFILES)} demo profiles. Pass --api-url or --export-json.")


if __name__ == "__main__":
    main()
