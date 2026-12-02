"""Structured JSON logging utility that never emits personal bio content."""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime
from typing import Any

_REDACTED_KEYS = frozenset({"bio", "authorization", "password", "token", "secret"})


def _scrub(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if str(k).lower() in _REDACTED_KEYS else _scrub(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_scrub(item) for item in obj]
    return obj


def get_logger(name: str) -> logging.Logger:
    """Return a logger configured at LOG_LEVEL (default INFO)."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    logger.propagate = False
    return logger


def log_event(logger: logging.Logger, level: str, event: str, **fields: Any) -> None:
    """Emit a single-line JSON log record with sensitive fields scrubbed."""
    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "level": level.upper(),
        "event": event,
        **_scrub(fields),
    }
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(json.dumps(record, default=str))
