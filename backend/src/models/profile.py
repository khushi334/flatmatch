"""Profile schema, validation, and sanitization (pure Python, no AWS deps)."""

from __future__ import annotations

import re
import uuid
from typing import Any

GENDERS = ("female", "male", "non_binary", "prefer_not_to_say")
GENDER_PREFERENCES = ("any", "same")
MOVE_IN_TIMEFRAMES = ("immediate", "within_1_month", "1_to_3_months", "flexible")
CLEANING_HABITS = ("daily", "few_times_a_week", "weekly", "rarely")
WORK_MODES = ("office", "wfh", "hybrid", "student")
DIETS = ("vegetarian", "eggetarian", "non_vegetarian", "vegan")
SMOKING_OPTIONS = ("never", "sometimes", "regularly")
DRINKING_OPTIONS = ("never", "social", "regularly")
GUEST_FREQUENCIES = ("never", "rarely", "sometimes", "often")
SOCIAL_STYLES = ("introvert", "balanced", "extrovert")
PET_OPTIONS = ("have", "ok", "not_ok")

_USER_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{3,64}$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ValidationError(ValueError):
    """Raised when profile input fails validation with field-level details."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def _sanitize_text(value: Any, max_len: int) -> str:
    if not isinstance(value, str):
        return ""
    cleaned = _CONTROL_CHARS_RE.sub("", value).strip()
    return cleaned[:max_len]


def _parse_int(data: dict[str, Any], key: str, low: int, high: int, errors: list[str], default: int | None = None) -> int | None:
    raw = data.get(key, default)
    if raw is None:
        errors.append(f"'{key}' is required.")
        return None
    if isinstance(raw, bool):
        errors.append(f"'{key}' must be an integer between {low} and {high}.")
        return None
    try:
        val = int(raw)
    except (TypeError, ValueError):
        errors.append(f"'{key}' must be an integer between {low} and {high}.")
        return None
    if val < low or val > high:
        errors.append(f"'{key}' must be between {low} and {high}.")
        return None
    return val


def _parse_bool(data: dict[str, Any], key: str, errors: list[str], default: bool | None = None) -> bool | None:
    raw = data.get(key, default)
    if raw is None:
        errors.append(f"'{key}' is required.")
        return None
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        lowered = raw.strip().lower()
        if lowered in ("true", "1", "yes"):
            return True
        if lowered in ("false", "0", "no"):
            return False
    errors.append(f"'{key}' must be a boolean.")
    return None


def _parse_enum(
    data: dict[str, Any],
    key: str,
    allowed: tuple[str, ...],
    errors: list[str],
    default: str | None = None,
) -> str | None:
    raw = data.get(key, default)
    if raw is None:
        errors.append(f"'{key}' is required and must be one of: {', '.join(allowed)}.")
        return None
    if not isinstance(raw, str):
        errors.append(f"'{key}' must be one of: {', '.join(allowed)}.")
        return None
    val = raw.strip().lower()
    if val not in allowed:
        errors.append(f"'{key}' must be one of: {', '.join(allowed)}.")
        return None
    return val


def validate_user_id(user_id: str) -> str:
    """Validate a path or query user_id string."""
    if not isinstance(user_id, str) or not _USER_ID_RE.match(user_id.strip()):
        raise ValidationError(["'user_id' must be 3-64 alphanumeric, hyphen, or underscore characters."])
    return user_id.strip()


def validate_and_normalize_profile(payload: dict[str, Any], forced_user_id: str | None = None) -> dict[str, Any]:
    """Validate all questionnaire fields and return a clean, normalized profile dict."""
    if not isinstance(payload, dict):
        raise ValidationError(["Request body must be a JSON object."])

    errors: list[str] = []

    if forced_user_id is not None:
        user_id = validate_user_id(forced_user_id)
    else:
        raw_id = payload.get("user_id")
        if raw_id is None or (isinstance(raw_id, str) and not raw_id.strip()):
            user_id = str(uuid.uuid4())
        elif not isinstance(raw_id, str) or not _USER_ID_RE.match(raw_id.strip()):
            errors.append("'user_id' must be 3-64 alphanumeric, hyphen, or underscore characters.")
            user_id = ""
        else:
            user_id = raw_id.strip()

    raw_name = payload.get("display_name")
    display_name = _sanitize_text(raw_name, 60) if isinstance(raw_name, str) else ""
    if len(display_name) < 2:
        errors.append("'display_name' is required and must be at least 2 characters.")

    age = _parse_int(payload, "age", 18, 99, errors)

    raw_city = payload.get("city")
    city = _sanitize_text(raw_city, 60) if isinstance(raw_city, str) else ""
    if len(city) < 2:
        errors.append("'city' is required and must be at least 2 characters.")

    raw_area = payload.get("area", "")
    if raw_area is not None and not isinstance(raw_area, str):
        errors.append("'area' must be a string.")
        area = ""
    else:
        area = _sanitize_text(raw_area or "", 60)

    budget_min = _parse_int(payload, "budget_min", 1000, 500000, errors)
    budget_max = _parse_int(payload, "budget_max", 1000, 500000, errors)
    if budget_min is not None and budget_max is not None and budget_min > budget_max:
        errors.append("'budget_min' cannot exceed 'budget_max'.")

    move_in_timeframe = _parse_enum(payload, "move_in_timeframe", MOVE_IN_TIMEFRAMES, errors)
    gender = _parse_enum(payload, "gender", GENDERS, errors, default="prefer_not_to_say")
    gender_preference = _parse_enum(payload, "gender_preference", GENDER_PREFERENCES, errors, default="any")
    if gender_preference == "same" and gender == "prefer_not_to_say":
        errors.append("Please provide 'gender' (other than 'prefer_not_to_say') when 'gender_preference' is 'same'.")

    sleep_hour = _parse_int(payload, "sleep_hour", 0, 23, errors)
    wake_hour = _parse_int(payload, "wake_hour", 0, 23, errors)
    light_sleeper = _parse_bool(payload, "light_sleeper", errors)

    cleanliness_level = _parse_int(payload, "cleanliness_level", 1, 5, errors)
    cleaning_habit = _parse_enum(payload, "cleaning_habit", CLEANING_HABITS, errors)

    work_mode = _parse_enum(payload, "work_mode", WORK_MODES, errors)
    work_start_hour = _parse_int(payload, "work_start_hour", 0, 23, errors, default=9)
    work_end_hour = _parse_int(payload, "work_end_hour", 0, 23, errors, default=18)

    diet = _parse_enum(payload, "diet", DIETS, errors)
    strict_veg_kitchen = _parse_bool(payload, "strict_veg_kitchen", errors, default=False)

    smoking = _parse_enum(payload, "smoking", SMOKING_OPTIONS, errors)
    ok_with_smoker = _parse_bool(payload, "ok_with_smoker", errors)
    drinking = _parse_enum(payload, "drinking", DRINKING_OPTIONS, errors)
    ok_with_drinking = _parse_bool(payload, "ok_with_drinking", errors)

    guests_frequency = _parse_enum(payload, "guests_frequency", GUEST_FREQUENCIES, errors)
    noise_level = _parse_int(payload, "noise_level", 1, 5, errors)
    social_style = _parse_enum(payload, "social_style", SOCIAL_STYLES, errors)

    pets = _parse_enum(payload, "pets", PET_OPTIONS, errors)
    shares_groceries = _parse_bool(payload, "shares_groceries", errors, default=False)

    raw_bio = payload.get("bio", "")
    if raw_bio is not None and not isinstance(raw_bio, str):
        errors.append("'bio' must be a string.")
        bio = ""
    else:
        raw_bio_clean = _CONTROL_CHARS_RE.sub("", raw_bio or "").strip()
        if len(raw_bio_clean) > 300:
            errors.append("'bio' must be 300 characters or fewer.")
        bio = raw_bio_clean[:300]

    if errors:
        raise ValidationError(errors)

    return {
        "user_id": user_id,
        "display_name": display_name,
        "age": age,
        "city": city,
        "area": area,
        "budget_min": budget_min,
        "budget_max": budget_max,
        "move_in_timeframe": move_in_timeframe,
        "gender": gender,
        "gender_preference": gender_preference,
        "sleep_hour": sleep_hour,
        "wake_hour": wake_hour,
        "light_sleeper": light_sleeper,
        "cleanliness_level": cleanliness_level,
        "cleaning_habit": cleaning_habit,
        "work_mode": work_mode,
        "work_start_hour": work_start_hour,
        "work_end_hour": work_end_hour,
        "diet": diet,
        "strict_veg_kitchen": strict_veg_kitchen,
        "smoking": smoking,
        "ok_with_smoker": ok_with_smoker,
        "drinking": drinking,
        "ok_with_drinking": ok_with_drinking,
        "guests_frequency": guests_frequency,
        "noise_level": noise_level,
        "social_style": social_style,
        "pets": pets,
        "shares_groceries": shares_groceries,
        "bio": bio,
    }


def redact_profile_for_peer(profile: dict[str, Any], is_matched: bool = False) -> dict[str, Any]:
    """Return a privacy-preserving view of another user's profile in auth mode.

    Hides exact budget figures and omits free-text bio unless the users match.
    """
    redacted = {
        "user_id": profile["user_id"],
        "display_name": profile["display_name"],
        "age": profile.get("age"),
        "city": profile["city"],
        "area": profile.get("area", ""),
        "move_in_timeframe": profile.get("move_in_timeframe"),
        "gender_preference": profile.get("gender_preference", "any"),
        "sleep_hour": profile.get("sleep_hour"),
        "wake_hour": profile.get("wake_hour"),
        "light_sleeper": profile.get("light_sleeper"),
        "cleanliness_level": profile.get("cleanliness_level"),
        "cleaning_habit": profile.get("cleaning_habit"),
        "work_mode": profile.get("work_mode"),
        "work_start_hour": profile.get("work_start_hour"),
        "work_end_hour": profile.get("work_end_hour"),
        "diet": profile.get("diet"),
        "strict_veg_kitchen": profile.get("strict_veg_kitchen", False),
        "smoking": profile.get("smoking"),
        "drinking": profile.get("drinking"),
        "guests_frequency": profile.get("guests_frequency"),
        "noise_level": profile.get("noise_level"),
        "social_style": profile.get("social_style"),
        "pets": profile.get("pets"),
        "shares_groceries": profile.get("shares_groceries", False),
        "budget_redacted": True,
    }
    if is_matched and profile.get("bio"):
        redacted["bio"] = profile["bio"]
    else:
        redacted["bio"] = ""
    return redacted
