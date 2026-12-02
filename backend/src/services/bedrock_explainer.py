"""Optional Amazon Bedrock Converse API explainer with MatchCache TTL & deterministic fallback."""

from __future__ import annotations

import os
from typing import Any

from services.dynamo import DynamoRepository
from services.logging_util import get_logger, log_event

logger = get_logger(__name__)


class BedrockExplainer:
    """Generates short 2-3 sentence match explanations using Bedrock Converse API when enabled."""

    def __init__(
        self,
        repo: DynamoRepository,
        bedrock_client: Any = None,
        use_bedrock: bool | None = None,
        model_id: str | None = None,
        cache_ttl_seconds: int = 86400,
    ) -> None:
        self.repo = repo
        self._client = bedrock_client
        self.use_bedrock = (
            use_bedrock
            if use_bedrock is not None
            else os.environ.get("USE_BEDROCK", "false").strip().lower() == "true"
        )
        self.model_id = model_id or os.environ.get("BEDROCK_MODEL_ID", "amazon.nova-micro-v1:0")
        self.cache_ttl_seconds = cache_ttl_seconds

    def _get_client(self) -> Any:
        if self._client is None:
            import boto3

            self._client = boto3.client("bedrock-runtime")
        return self._client

    def _build_prompt(self, match: dict[str, Any]) -> str:
        name = match["candidate"].get("display_name", "this candidate")
        score = match["total_score"]
        strengths = "; ".join(match.get("strengths") or []) or "Baseline compatibility met"
        frictions = "; ".join(match.get("friction_points") or []) or "None"
        cats = ", ".join(f"{k}={int(round(v * 100))}%" for k, v in match["category_scores"].items())
        return (
            "Write 2 to 3 friendly, plain-English sentences explaining why two flatmates scored "
            f"{score}/100 with candidate {name}. Use ONLY these facts—do not invent details:\n"
            f"- Category percentages: {cats}\n"
            f"- Strengths: {strengths}\n"
            f"- Potential frictions: {frictions}"
        )

    def _invoke_converse(self, prompt: str) -> str:
        client = self._get_client()
        response = client.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 200, "temperature": 0.3},
        )
        content_blocks = response.get("output", {}).get("message", {}).get("content", [])
        text_parts = [block.get("text", "") for block in content_blocks if isinstance(block, dict)]
        text = " ".join(part.strip() for part in text_parts if part.strip()).strip()
        if not text:
            raise ValueError("Empty text returned from Bedrock Converse API.")
        return text

    def enrich_matches(self, user_id: str, matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Enrich ONLY the top 3 matches via Bedrock when USE_BEDROCK=true, caching in MatchCache."""
        if not self.use_bedrock or not matches:
            return matches

        for idx, match in enumerate(matches[:3]):
            cand_id = match["candidate"].get("user_id", f"idx-{idx}")
            cache_key = f"exp#{user_id}#{cand_id}#{match['total_score']}#{self.model_id}"

            try:
                cached = self.repo.get_cached_matches(cache_key)
                if cached and cached.get("payload", {}).get("explanation"):
                    match["explanation"] = cached["payload"]["explanation"]
                    match["ai_generated"] = True
                    log_event(logger, "INFO", "bedrock_cache_hit", user_id=user_id, candidate_id=cand_id)
                    continue

                prompt = self._build_prompt(match)
                ai_text = self._invoke_converse(prompt)
                match["explanation"] = ai_text
                match["ai_generated"] = True
                self.repo.put_cached_matches(
                    cache_key,
                    {"explanation": ai_text},
                    ttl_seconds=self.cache_ttl_seconds,
                )
                log_event(logger, "INFO", "bedrock_explanation_generated", user_id=user_id, candidate_id=cand_id)
            except Exception as exc:
                # Fall back silently to the rule-based template explanation already on the match
                log_event(
                    logger,
                    "WARNING",
                    "bedrock_fallback_used",
                    user_id=user_id,
                    candidate_id=cand_id,
                    reason=type(exc).__name__,
                )
                match["ai_generated"] = False

        return matches
