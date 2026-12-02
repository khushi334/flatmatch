"""POST /seed Lambda handler (gated by DEMO_MODE=true)."""

from __future__ import annotations

import os
from typing import Any

from handlers.common import json_response
from models.demo_profiles import DEMO_PROFILES
from services.dynamo import DynamoRepository
from services.logging_util import get_logger, log_event

logger = get_logger(__name__)


def lambda_handler(event: dict[str, Any], context: Any, repo: DynamoRepository | None = None) -> dict[str, Any]:
    """Load demo profiles into DynamoDB only when DEMO_MODE is explicitly enabled."""
    if os.environ.get("DEMO_MODE", "false").strip().lower() != "true":
        log_event(logger, "WARNING", "seed_rejected_demo_disabled")
        return json_response(403, {"error": "Seed endpoint is disabled (DEMO_MODE is false)."})

    repository = repo or DynamoRepository()
    inserted = repository.batch_put_profiles(DEMO_PROFILES)
    log_event(logger, "INFO", "demo_profiles_seeded", count=inserted)
    return json_response(
        200,
        {
            "message": f"Seeded {inserted} demo profiles.",
            "count": inserted,
            "user_ids": [p["user_id"] for p in DEMO_PROFILES],
        },
    )
