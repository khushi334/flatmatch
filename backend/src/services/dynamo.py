"""DynamoDB repository helpers for Profiles and MatchCache tables."""

from __future__ import annotations

import os
import time
from decimal import Decimal
from typing import Any


def _to_dynamo(value: Any) -> Any:
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_dynamo(v) for v in value]
    return value


def _from_dynamo(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    return value


class DynamoRepository:
    """Thin wrapper over DynamoDB Profiles and MatchCache tables."""

    def __init__(
        self,
        profiles_table_name: str | None = None,
        cache_table_name: str | None = None,
        dynamodb_resource: Any = None,
    ) -> None:
        if dynamodb_resource is None:
            import boto3

            dynamodb_resource = boto3.resource("dynamodb")
        self._resource = dynamodb_resource
        self._profiles_name = profiles_table_name or os.environ.get("PROFILES_TABLE", "")
        self._cache_name = cache_table_name or os.environ.get("MATCH_CACHE_TABLE", "")

    @property
    def profiles_table(self) -> Any:
        return self._resource.Table(self._profiles_name)

    @property
    def cache_table(self) -> Any:
        return self._resource.Table(self._cache_name)

    def put_profile(self, profile: dict[str, Any]) -> dict[str, Any]:
        item = dict(profile)
        item["updated_at"] = int(time.time())
        self.profiles_table.put_item(Item=_to_dynamo(item))
        return item

    def get_profile(self, user_id: str) -> dict[str, Any] | None:
        resp = self.profiles_table.get_item(Key={"user_id": user_id})
        item = resp.get("Item")
        return _from_dynamo(item) if item else None

    def list_profiles(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        scan_kwargs: dict[str, Any] = {}
        while True:
            resp = self.profiles_table.scan(**scan_kwargs)
            items.extend(_from_dynamo(it) for it in resp.get("Items", []))
            last_key = resp.get("LastEvaluatedKey")
            if not last_key:
                break
            scan_kwargs["ExclusiveStartKey"] = last_key
        return items

    def batch_put_profiles(self, profiles: list[dict[str, Any]]) -> int:
        now = int(time.time())
        with self.profiles_table.batch_writer() as batch:
            for profile in profiles:
                item = dict(profile)
                item["updated_at"] = now
                batch.put_item(Item=_to_dynamo(item))
        return len(profiles)

    def get_cached_matches(self, cache_key: str) -> dict[str, Any] | None:
        if not self._cache_name:
            return None
        resp = self.cache_table.get_item(Key={"user_id": cache_key})
        item = resp.get("Item")
        if not item:
            return None
        parsed = _from_dynamo(item)
        if parsed.get("ttl", 0) < int(time.time()):
            return None
        return parsed

    def put_cached_matches(self, cache_key: str, payload: dict[str, Any], ttl_seconds: int = 3600) -> None:
        if not self._cache_name:
            return
        item = {
            "user_id": cache_key,
            "payload": payload,
            "ttl": int(time.time()) + ttl_seconds,
            "cached_at": int(time.time()),
        }
        self.cache_table.put_item(Item=_to_dynamo(item))
