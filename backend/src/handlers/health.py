"""GET /health Lambda handler."""

from __future__ import annotations

import os
from typing import Any

from handlers.common import json_response
from services.logging_util import get_logger, log_event

logger = get_logger(__name__)


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Return service health and non-secret feature flags."""
    log_event(logger, "INFO", "health_check")
    return json_response(
        200,
        {
            "status": "ok",
            "service": "flatmatch-api",
            "environment": os.environ.get("ENVIRONMENT", "dev"),
            "use_bedrock": os.environ.get("USE_BEDROCK", "false").lower() == "true",
            "auth_enabled": os.environ.get("AUTH_ENABLED", "false").lower() == "true",
            "demo_mode": os.environ.get("DEMO_MODE", "false").lower() == "true",
        },
    )
