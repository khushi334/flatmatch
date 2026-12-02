"""Shared HTTP API Gateway v2 helpers for Lambda handlers."""

from __future__ import annotations

import json
import os
from typing import Any


def json_response(status_code: int, body: dict[str, Any], extra_headers: dict[str, str] | None = None) -> dict[str, Any]:
    """Build an API Gateway HTTP API v2 JSON response."""
    headers = {
        "Content-Type": "application/json",
        "X-Content-Type-Options": "nosniff",
    }
    if extra_headers:
        headers.update(extra_headers)
    return {
        "statusCode": status_code,
        "headers": headers,
        "body": json.dumps(body, default=str),
    }


def parse_json_body(event: dict[str, Any]) -> dict[str, Any]:
    """Decode JSON request body safely."""
    raw = event.get("body")
    if not raw:
        raise ValueError("Request body is required.")
    if event.get("isBase64Encoded"):
        import base64
        raw = base64.b64decode(raw).decode("utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")
    return data


def is_auth_enabled() -> bool:
    return os.environ.get("AUTH_ENABLED", "false").strip().lower() == "true"


def get_authenticated_user_id(event: dict[str, Any]) -> str | None:
    """Extract JWT subject (`sub`) from API Gateway HTTP API v2 JWT authorizer context."""
    request_ctx = event.get("requestContext") or {}
    authorizer = request_ctx.get("authorizer") or {}
    jwt_info = authorizer.get("jwt") or {}
    claims = jwt_info.get("claims") or {}
    sub = claims.get("sub")
    return str(sub) if sub else None
