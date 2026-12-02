"""GET /matches/{user_id} and GET /compare Lambda handler."""

from __future__ import annotations

from typing import Any

from handlers.common import get_authenticated_user_id, is_auth_enabled, json_response
from matching.engine import find_top_matches, score_pair, summarize_city_dealbreakers, template_explanation
from models.profile import ValidationError, redact_profile_for_peer, validate_user_id
from services.bedrock_explainer import BedrockExplainer
from services.dynamo import DynamoRepository
from services.logging_util import get_logger, log_event

logger = get_logger(__name__)


def lambda_handler(
    event: dict[str, Any],
    context: Any,
    repo: DynamoRepository | None = None,
    explainer: Any = None,
) -> dict[str, Any]:
    """Route GET /matches/{user_id} and GET /compare."""
    repository = repo or DynamoRepository()
    raw_path = event.get("rawPath", "")
    route_key = event.get("routeKey", "")
    path_params = event.get("pathParameters") or {}
    query_params = event.get("queryStringParameters") or {}

    if "compare" in raw_path or "compare" in route_key:
        return _handle_compare(event, query_params, repository)

    user_id = path_params.get("user_id", "")
    return _handle_matches(event, user_id, query_params, repository, explainer=explainer)


def _handle_matches(
    event: dict[str, Any],
    raw_user_id: str,
    query_params: dict[str, str],
    repo: DynamoRepository,
    explainer: Any = None,
) -> dict[str, Any]:
    try:
        user_id = validate_user_id(raw_user_id)
    except ValidationError as exc:
        return json_response(400, {"error": exc.errors[0]})

    if is_auth_enabled():
        auth_sub = get_authenticated_user_id(event)
        if not auth_sub:
            return json_response(401, {"error": "Authentication required."})
        if auth_sub != user_id:
            return json_response(403, {"error": "You can only view matches for your own profile."})

    raw_limit = query_params.get("limit", "5")
    try:
        limit = int(raw_limit)
        if limit < 1 or limit > 25:
            raise ValueError
    except ValueError:
        return json_response(400, {"error": "'limit' must be an integer between 1 and 25."})

    target = repo.get_profile(user_id)
    if not target:
        return json_response(404, {"error": "Profile not found."})

    all_profiles = repo.list_profiles()
    matches = find_top_matches(target, all_profiles, limit=limit)
    excluded_summary = summarize_city_dealbreakers(target, all_profiles)

    # Phase 3: optional Bedrock explanation enrichment for top 3 matches
    active_explainer = explainer if explainer is not None else BedrockExplainer(repo=repo)
    matches = active_explainer.enrich_matches(user_id, matches)

    serialized_matches = []
    for item in matches:
        cand = item["candidate"]
        if is_auth_enabled():
            cand = redact_profile_for_peer(cand, is_matched=True)
        serialized_matches.append(
            {
                "candidate": cand,
                "total_score": item["total_score"],
                "category_scores": item["category_scores"],
                "weighted_points": item["weighted_points"],
                "strengths": item["strengths"],
                "friction_points": item["friction_points"],
                "explanation": item["explanation"],
                "ai_generated": bool(item.get("ai_generated", False)),
            }
        )

    log_event(logger, "INFO", "matches_computed", user_id=user_id, count=len(serialized_matches))
    return json_response(
        200,
        {
            "user_id": user_id,
            "count": len(serialized_matches),
            "matches": serialized_matches,
            "excluded_summary": excluded_summary,
        },
    )


def _handle_compare(
    event: dict[str, Any],
    query_params: dict[str, str],
    repo: DynamoRepository,
) -> dict[str, Any]:
    raw_a = query_params.get("a", "")
    raw_b = query_params.get("b", "")
    try:
        id_a = validate_user_id(raw_a)
        id_b = validate_user_id(raw_b)
    except ValidationError as exc:
        return json_response(400, {"error": exc.errors[0]})

    if is_auth_enabled():
        auth_sub = get_authenticated_user_id(event)
        if not auth_sub:
            return json_response(401, {"error": "Authentication required."})
        if auth_sub not in (id_a, id_b):
            return json_response(403, {"error": "You can only compare profiles that include your own account."})

    prof_a = repo.get_profile(id_a)
    prof_b = repo.get_profile(id_b)
    if not prof_a or not prof_b:
        return json_response(404, {"error": "One or both profiles were not found."})

    comparison = score_pair(prof_a, prof_b)
    comparison["explanation"] = (
        template_explanation(
            prof_b["display_name"],
            comparison["total_score"],
            comparison["strengths"],
            comparison["friction_points"],
        )
        if comparison["compatible"]
        else f"Dealbreaker conflict: {', '.join(comparison['dealbreakers'])}."
    )

    if is_auth_enabled():
        auth_sub = get_authenticated_user_id(event)
        is_matched = bool(comparison["compatible"])
        if auth_sub != id_a:
            prof_a = redact_profile_for_peer(prof_a, is_matched=is_matched)
        if auth_sub != id_b:
            prof_b = redact_profile_for_peer(prof_b, is_matched=is_matched)

    log_event(logger, "INFO", "profiles_compared", user_a=id_a, user_b=id_b, compatible=comparison["compatible"])
    return json_response(
        200,
        {
            "user_a": prof_a,
            "user_b": prof_b,
            "comparison": comparison,
        },
    )
