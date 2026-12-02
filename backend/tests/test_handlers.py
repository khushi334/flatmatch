"""Integration-style unit tests for Lambda handlers using an in-memory fake repository."""

from __future__ import annotations

import json
import logging

from handlers import health, matches, profiles, seed
from models.demo_profiles import DEMO_PROFILES
from services.bedrock_explainer import BedrockExplainer
from services.logging_util import log_event


class InMemoryRepo:
    """In-memory stand-in for DynamoRepository during tests."""

    def __init__(self, initial: list[dict] | None = None) -> None:
        self.profiles: dict[str, dict] = {p["user_id"]: dict(p) for p in (initial or [])}
        self.cache: dict[str, dict] = {}

    def put_profile(self, profile: dict) -> dict:
        self.profiles[profile["user_id"]] = dict(profile)
        return dict(profile)

    def get_profile(self, user_id: str) -> dict | None:
        item = self.profiles.get(user_id)
        return dict(item) if item else None

    def list_profiles(self) -> list[dict]:
        return [dict(v) for v in self.profiles.values()]

    def batch_put_profiles(self, items: list[dict]) -> int:
        for item in items:
            self.profiles[item["user_id"]] = dict(item)
        return len(items)

    def get_cached_matches(self, cache_key: str) -> dict | None:
        return self.cache.get(cache_key)

    def put_cached_matches(self, cache_key: str, payload: dict, ttl_seconds: int = 3600) -> None:
        self.cache[cache_key] = {"user_id": cache_key, "payload": payload}


def test_health_handler() -> None:
    resp = health.lambda_handler({}, None)
    assert resp["statusCode"] == 200
    body = json.loads(resp["body"])
    assert body["status"] == "ok"


def test_profiles_create_bad_input_returns_400() -> None:
    repo = InMemoryRepo()
    event = {
        "requestContext": {"http": {"method": "POST"}},
        "body": json.dumps({"display_name": "A"}),
    }
    resp = profiles.lambda_handler(event, None, repo=repo)
    assert resp["statusCode"] == 400
    body = json.loads(resp["body"])
    assert body["error"] == "Validation failed"
    assert len(body["details"]) > 0


def test_profiles_create_and_get_roundtrip() -> None:
    repo = InMemoryRepo()
    payload = dict(DEMO_PROFILES[0])
    post_event = {
        "requestContext": {"http": {"method": "POST"}},
        "body": json.dumps(payload),
    }
    post_resp = profiles.lambda_handler(post_event, None, repo=repo)
    assert post_resp["statusCode"] == 200

    get_event = {
        "requestContext": {"http": {"method": "GET"}},
        "pathParameters": {"user_id": payload["user_id"]},
    }
    get_resp = profiles.lambda_handler(get_event, None, repo=repo)
    assert get_resp["statusCode"] == 200
    assert json.loads(get_resp["body"])["profile"]["display_name"] == payload["display_name"]


def test_matches_and_compare_handlers() -> None:
    repo = InMemoryRepo(DEMO_PROFILES)
    match_event = {
        "rawPath": "/matches/demo-aarav-blr",
        "pathParameters": {"user_id": "demo-aarav-blr"},
        "queryStringParameters": {"limit": "3"},
    }
    resp = matches.lambda_handler(match_event, None, repo=repo)
    assert resp["statusCode"] == 200
    body = json.loads(resp["body"])
    assert body["count"] == 3
    assert all(m["candidate"]["city"] == "Bengaluru" for m in body["matches"])

    compare_event = {
        "rawPath": "/compare",
        "queryStringParameters": {"a": "demo-aarav-blr", "b": "demo-meera-blr"},
    }
    cmp_resp = matches.lambda_handler(compare_event, None, repo=repo)
    assert cmp_resp["statusCode"] == 200
    cmp_body = json.loads(cmp_resp["body"])
    assert "category_scores" in cmp_body["comparison"]


def test_seed_handler_respects_demo_mode(monkeypatch) -> None:
    repo = InMemoryRepo()
    monkeypatch.setenv("DEMO_MODE", "false")
    resp_off = seed.lambda_handler({}, None, repo=repo)
    assert resp_off["statusCode"] == 403

    monkeypatch.setenv("DEMO_MODE", "true")
    resp_on = seed.lambda_handler({}, None, repo=repo)
    assert resp_on["statusCode"] == 200
    assert json.loads(resp_on["body"])["count"] == 25


def test_structured_logger_never_logs_bio(caplog) -> None:
    logger = logging.getLogger("test_scrub")
    logger.setLevel(logging.INFO)
    logger.propagate = True
    with caplog.at_level(logging.INFO):
        log_event(logger, "INFO", "profile_saved", user_id="u1", bio="My secret personal bio")
    assert "My secret personal bio" not in caplog.text
    assert "[REDACTED]" in caplog.text


class FakeBedrockClient:
    def __init__(self, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    def converse(self, **kwargs) -> dict:
        self.calls += 1
        assert kwargs["inferenceConfig"]["maxTokens"] == 200
        if self.fail:
            raise RuntimeError("Bedrock throttled")
        return {
            "output": {
                "message": {
                    "content": [{"text": "Great sleep and cleanliness alignment make you a strong match."}]
                }
            }
        }


def test_bedrock_explainer_top_3_and_cache_hit() -> None:
    extra = dict(DEMO_PROFILES[0])
    extra["user_id"] = "demo-extra-blr"
    extra["display_name"] = "Extra Match"
    repo = InMemoryRepo([*DEMO_PROFILES, extra])
    fake_bedrock = FakeBedrockClient()
    explainer = BedrockExplainer(repo=repo, bedrock_client=fake_bedrock, use_bedrock=True, model_id="test-model")

    event = {
        "rawPath": "/matches/demo-aarav-blr",
        "pathParameters": {"user_id": "demo-aarav-blr"},
        "queryStringParameters": {"limit": "5"},
    }
    resp1 = matches.lambda_handler(event, None, repo=repo, explainer=explainer)
    body1 = json.loads(resp1["body"])
    assert body1["count"] == 5
    # Only top 3 get Bedrock AI explanations
    assert [m["ai_generated"] for m in body1["matches"]] == [True, True, True, False, False]
    assert fake_bedrock.calls == 3

    # Second call hits MatchCache and makes 0 additional Bedrock calls
    resp2 = matches.lambda_handler(event, None, repo=repo, explainer=explainer)
    body2 = json.loads(resp2["body"])
    assert fake_bedrock.calls == 3
    assert body2["matches"][0]["ai_generated"] is True


def test_bedrock_explainer_falls_back_gracefully_on_error() -> None:
    repo = InMemoryRepo(DEMO_PROFILES)
    failing_bedrock = FakeBedrockClient(fail=True)
    explainer = BedrockExplainer(repo=repo, bedrock_client=failing_bedrock, use_bedrock=True)

    event = {
        "rawPath": "/matches/demo-aarav-blr",
        "pathParameters": {"user_id": "demo-aarav-blr"},
        "queryStringParameters": {"limit": "3"},
    }
    resp = matches.lambda_handler(event, None, repo=repo, explainer=explainer)
    assert resp["statusCode"] == 200
    body = json.loads(resp["body"])
    assert all(m["ai_generated"] is False for m in body["matches"])
    assert all("compatibility score" in m["explanation"] for m in body["matches"])


def test_auth_mode_enforces_ownership_and_peer_redaction(monkeypatch) -> None:
    monkeypatch.setenv("AUTH_ENABLED", "true")
    repo = InMemoryRepo(DEMO_PROFILES)

    # 1. Missing JWT returns 401
    unauth_event = {
        "requestContext": {"http": {"method": "GET"}},
        "pathParameters": {"user_id": "demo-aarav-blr"},
    }
    assert profiles.lambda_handler(unauth_event, None, repo=repo)["statusCode"] == 401

    # 2. Reading another user's profile redacts exact budget and unmatched bio
    peer_get_event = {
        "requestContext": {
            "http": {"method": "GET"},
            "authorizer": {"jwt": {"claims": {"sub": "user-sub-123"}}},
        },
        "pathParameters": {"user_id": "demo-aarav-blr"},
    }
    peer_resp = profiles.lambda_handler(peer_get_event, None, repo=repo)
    assert peer_resp["statusCode"] == 200
    peer_prof = json.loads(peer_resp["body"])["profile"]
    assert peer_prof["budget_redacted"] is True
    assert "budget_min" not in peer_prof
    assert peer_prof["bio"] == ""

    # 3. POST /profiles forces user_id = JWT sub
    payload = dict(DEMO_PROFILES[0])
    payload["user_id"] = "attempted-spoof-id"
    post_event = {
        "requestContext": {
            "http": {"method": "POST"},
            "authorizer": {"jwt": {"claims": {"sub": "user-sub-123"}}},
        },
        "body": json.dumps(payload),
    }
    post_resp = profiles.lambda_handler(post_event, None, repo=repo)
    assert post_resp["statusCode"] == 200
    assert json.loads(post_resp["body"])["profile"]["user_id"] == "user-sub-123"

    # 4. Reading another user's matches returns 403
    other_matches_event = {
        "rawPath": "/matches/demo-aarav-blr",
        "requestContext": {"authorizer": {"jwt": {"claims": {"sub": "user-sub-123"}}}},
        "pathParameters": {"user_id": "demo-aarav-blr"},
    }
    assert matches.lambda_handler(other_matches_event, None, repo=repo)["statusCode"] == 403

