"""Unit tests for questionnaire validation and redaction."""

from __future__ import annotations

import pytest

from models.profile import (
    ValidationError,
    redact_profile_for_peer,
    validate_and_normalize_profile,
)


def _valid_payload() -> dict:
    return {
        "display_name": "  Aarav Sharma  ",
        "age": 25,
        "city": "Bengaluru",
        "area": "Indiranagar",
        "budget_min": 12000,
        "budget_max": 20000,
        "move_in_timeframe": "within_1_month",
        "gender": "male",
        "gender_preference": "any",
        "sleep_hour": 23,
        "wake_hour": 7,
        "light_sleeper": False,
        "cleanliness_level": 4,
        "cleaning_habit": "few_times_a_week",
        "work_mode": "hybrid",
        "work_start_hour": 10,
        "work_end_hour": 19,
        "diet": "eggetarian",
        "strict_veg_kitchen": False,
        "smoking": "never",
        "ok_with_smoker": False,
        "drinking": "social",
        "ok_with_drinking": True,
        "guests_frequency": "sometimes",
        "noise_level": 3,
        "social_style": "balanced",
        "pets": "ok",
        "shares_groceries": True,
        "bio": "Loves coffee and weekend cycling.",
    }


def test_valid_profile_generates_uuid_and_normalizes() -> None:
    prof = validate_and_normalize_profile(_valid_payload())
    assert prof["display_name"] == "Aarav Sharma"
    assert len(prof["user_id"]) >= 8


def test_invalid_budget_range_raises_validation_error() -> None:
    payload = _valid_payload()
    payload["budget_min"] = 25000
    payload["budget_max"] = 15000
    with pytest.raises(ValidationError) as exc:
        validate_and_normalize_profile(payload)
    assert any("budget_min" in msg for msg in exc.value.errors)


def test_same_gender_pref_requires_declared_gender() -> None:
    payload = _valid_payload()
    payload["gender"] = "prefer_not_to_say"
    payload["gender_preference"] = "same"
    with pytest.raises(ValidationError) as exc:
        validate_and_normalize_profile(payload)
    assert any("gender" in msg for msg in exc.value.errors)


def test_bio_over_300_chars_rejected() -> None:
    payload = _valid_payload()
    payload["bio"] = "x" * 301
    with pytest.raises(ValidationError) as exc:
        validate_and_normalize_profile(payload)
    assert any("bio" in msg for msg in exc.value.errors)


def test_invalid_hours_and_enums_rejected() -> None:
    payload = _valid_payload()
    payload["sleep_hour"] = 25
    payload["diet"] = "keto"
    with pytest.raises(ValidationError) as exc:
        validate_and_normalize_profile(payload)
    assert len(exc.value.errors) >= 2


def test_redact_profile_for_peer_hides_budget_and_unmatched_bio() -> None:
    prof = validate_and_normalize_profile(_valid_payload())
    unmatched_view = redact_profile_for_peer(prof, is_matched=False)
    assert "budget_min" not in unmatched_view
    assert "budget_max" not in unmatched_view
    assert unmatched_view["budget_redacted"] is True
    assert unmatched_view["bio"] == ""

    matched_view = redact_profile_for_peer(prof, is_matched=True)
    assert matched_view["bio"] == prof["bio"]
