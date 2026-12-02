"""POST /profiles and GET /profiles/{user_id} Lambda handler."""

from __future__ import annotations

from typing import Any

from handlers.common import (
    get_authenticated_user_id,
    is_auth_enabled,
    json_response,
    parse_json_body,
)
from models.profile import (
    ValidationError,
    redact_profile_for_peer,
    validate_and_normalize_profile,
    validate_user_id,
)
from services.dynamo import DynamoRepository
from services.logging_util import get_logger, log_event

logger = get_logger(__name__)


def lambda_handler(event: dict[str, Any], context: Any, repo: DynamoRepository | None = None) -> dict[str, Any]:
    """Handle profile creation/update and retrieval."""
    repository = repo or DynamoRepository()
    http = (event.get("requestContext") or {}).get("http") or {}
    method = http.get("method", "").upper()
    path_params = event.get("pathParameters") or {}

    if method == "POST":
        return _handle_create_or_update(event, repository)
    if method == "GET":
        user_id = path_params.get("user_id", "")
        return _handle_get(event, user_id, repository)
    return json_response(405, {"error": f"Method {method or 'UNKNOWN'} not allowed."})


def _handle_create_or_update(event: dict[str, Any], repo: DynamoRepository) -> dict[str, Any]:
    try:
        payload = parse_json_body(event)
    except ValueError as exc:
        return json_response(400, {"error": str(exc)})

    forced_id: str | None = None
    if is_auth_enabled():
        auth_sub = get_authenticated_user_id(event)
        if not auth_sub:
            return json_response(401, {"error": "Authentication required."})
        forced_id = auth_sub

    try:
        profile = validate_and_normalize_profile(payload, forced_user_id=forced_id)
    except ValidationError as exc:
        log_event(logger, "WARNING", "profile_validation_failed", error_count=len(exc.errors))
        return json_response(400, {"error": "Validation failed", "details": exc.errors})

    saved = repo.put_profile(profile)
    log_event(logger, "INFO", "profile_saved", user_id=saved["user_id"], city=saved["city"])
    return json_response(200, {"profile": saved})


def _handle_get(event: dict[str, Any], raw_user_id: str, repo: DynamoRepository) -> dict[str, Any]:
    try:
        user_id = validate_user_id(raw_user_id)
    except ValidationError as exc:
        return json_response(400, {"error": exc.errors[0]})

    profile = repo.get_profile(user_id)
    if not profile:
        return json_response(404, {"error": "Profile not found."})

    if is_auth_enabled():
        auth_sub = get_authenticated_user_id(event)
        if not auth_sub:
            return json_response(401, {"error": "Authentication required."})
        if auth_sub != user_id:
            profile = redact_profile_for_peer(profile, is_matched=False)

    log_event(logger, "INFO", "profile_fetched", user_id=user_id, auth_enabled=is_auth_enabled())
    return json_response(200, {"profile": profile})
