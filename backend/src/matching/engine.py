"""Pure-Python explainable roommate compatibility engine (zero AWS dependencies)."""

from __future__ import annotations

from typing import Any

# Category weights summing to 100. Update here to tune importance.
DEFAULT_WEIGHTS: dict[str, int] = {
    "sleep": 20,
    "cleanliness": 20,
    "work_schedule": 10,
    "diet": 10,
    "noise_and_guests": 15,
    "social_style": 10,
    "budget": 10,
    "move_in": 5,
}

assert sum(DEFAULT_WEIGHTS.values()) == 100, "Matching weights must sum to 100."

_HABIT_ORDER = {"rarely": 0, "weekly": 1, "few_times_a_week": 2, "daily": 3}
_GUEST_ORDER = {"never": 0, "rarely": 1, "sometimes": 2, "often": 3}
_MOVE_IN_ORDER = {"immediate": 0, "within_1_month": 1, "1_to_3_months": 2}

_DIET_COMPAT: dict[frozenset[str], float] = {
    frozenset({"vegetarian"}): 1.0,
    frozenset({"vegan"}): 1.0,
    frozenset({"eggetarian"}): 1.0,
    frozenset({"non_vegetarian"}): 1.0,
    frozenset({"vegetarian", "vegan"}): 0.85,
    frozenset({"vegetarian", "eggetarian"}): 0.70,
    frozenset({"vegan", "eggetarian"}): 0.60,
    frozenset({"eggetarian", "non_vegetarian"}): 0.75,
    frozenset({"vegetarian", "non_vegetarian"}): 0.50,
    frozenset({"vegan", "non_vegetarian"}): 0.40,
}

_SOCIAL_COMPAT: dict[frozenset[str], float] = {
    frozenset({"introvert"}): 1.0,
    frozenset({"balanced"}): 1.0,
    frozenset({"extrovert"}): 1.0,
    frozenset({"introvert", "balanced"}): 0.85,
    frozenset({"balanced", "extrovert"}): 0.85,
    frozenset({"introvert", "extrovert"}): 0.55,
}


def circular_hour_diff(h1: int, h2: int) -> int:
    """Return shortest distance in hours between two hours on a 24-hour clock."""
    diff = abs((h1 % 24) - (h2 % 24))
    return min(diff, 24 - diff)


def _evening_order(hour: int) -> int:
    """Map 24h clock onto an evening-centric timeline (18:00 = 0 .. 17:00 = 23)."""
    return (hour - 18) % 24


def _norm_str(value: Any) -> str:
    return str(value or "").strip().lower()


def check_hard_filters(user_a: dict[str, Any], user_b: dict[str, Any]) -> list[str]:
    """Return a list of symmetric dealbreaker reasons; empty list means compatible."""
    reasons: list[str] = []

    # 1. City must match
    if _norm_str(user_a.get("city")) != _norm_str(user_b.get("city")):
        reasons.append("Different cities")

    # 2. Budget ranges must overlap
    a_min = int(user_a.get("budget_min", 0))
    a_max = int(user_a.get("budget_max", 0))
    b_min = int(user_b.get("budget_min", 0))
    b_max = int(user_b.get("budget_max", 0))
    if max(a_min, b_min) > min(a_max, b_max):
        reasons.append("Budget ranges do not overlap")

    # 3. Gender preference (symmetric check either way)
    a_pref = _norm_str(user_a.get("gender_preference", "any"))
    b_pref = _norm_str(user_b.get("gender_preference", "any"))
    a_gender = _norm_str(user_a.get("gender", "prefer_not_to_say"))
    b_gender = _norm_str(user_b.get("gender", "prefer_not_to_say"))
    if a_pref == "same" or b_pref == "same":
        if a_gender in ("", "prefer_not_to_say") or b_gender in ("", "prefer_not_to_say") or a_gender != b_gender:
            reasons.append("Gender preference conflict")

    # 4. Strict vegetarian-only kitchen flag
    a_strict_veg = bool(user_a.get("strict_veg_kitchen", False))
    b_strict_veg = bool(user_b.get("strict_veg_kitchen", False))
    a_diet = _norm_str(user_a.get("diet"))
    b_diet = _norm_str(user_b.get("diet"))
    non_veg_kitchen_diets = {"non_vegetarian", "eggetarian"}
    if (a_strict_veg and b_diet in non_veg_kitchen_diets) or (b_strict_veg and a_diet in non_veg_kitchen_diets):
        reasons.append("Strict vegetarian-only kitchen requirement conflict")

    # 5. Smoking conflict
    a_smoke = _norm_str(user_a.get("smoking", "never"))
    b_smoke = _norm_str(user_b.get("smoking", "never"))
    a_ok_smoke = bool(user_a.get("ok_with_smoker", False))
    b_ok_smoke = bool(user_b.get("ok_with_smoker", False))
    if (a_smoke != "never" and not b_ok_smoke) or (b_smoke != "never" and not a_ok_smoke):
        reasons.append("Smoking preference conflict")

    # 6. Drinking conflict
    a_drink = _norm_str(user_a.get("drinking", "never"))
    b_drink = _norm_str(user_b.get("drinking", "never"))
    a_ok_drink = bool(user_a.get("ok_with_drinking", False))
    b_ok_drink = bool(user_b.get("ok_with_drinking", False))
    if (a_drink != "never" and not b_ok_drink) or (b_drink != "never" and not a_ok_drink):
        reasons.append("Drinking-at-home preference conflict")

    # 7. Pets conflict
    a_pets = _norm_str(user_a.get("pets", "ok"))
    b_pets = _norm_str(user_b.get("pets", "ok"))
    if (a_pets == "not_ok" and b_pets == "have") or (b_pets == "not_ok" and a_pets == "have"):
        reasons.append("Pet preference conflict")

    return reasons


def _score_sleep(a: dict[str, Any], b: dict[str, Any]) -> tuple[float, bool]:
    s_a = int(a.get("sleep_hour", 23))
    s_b = int(b.get("sleep_hour", 23))
    diff = circular_hour_diff(s_a, s_b)
    if diff <= 1:
        base = 1.0
    elif diff >= 5:
        base = 0.0
    else:
        base = 1.0 - (diff - 1) / 4.0

    # Symmetric light-sleeper penalty when one is light sleeper and the other sleeps >= 2h later
    a_light = bool(a.get("light_sleeper", False))
    b_light = bool(b.get("light_sleeper", False))
    ea = _evening_order(s_a)
    eb = _evening_order(s_b)
    light_penalty = (a_light and (eb - ea) >= 2) or (b_light and (ea - eb) >= 2)
    if light_penalty:
        base = max(0.0, base - 0.20)
    return round(base, 4), light_penalty


def _score_cleanliness(a: dict[str, Any], b: dict[str, Any]) -> float:
    lvl_a = int(a.get("cleanliness_level", 3))
    lvl_b = int(b.get("cleanliness_level", 3))
    d_lvl = abs(lvl_a - lvl_b)
    level_score = 1.0 - (d_lvl / 4.0) ** 1.5

    hab_a = _HABIT_ORDER.get(_norm_str(a.get("cleaning_habit", "weekly")), 1)
    hab_b = _HABIT_ORDER.get(_norm_str(b.get("cleaning_habit", "weekly")), 1)
    d_hab = abs(hab_a - hab_b)
    habit_score = 1.0 - (d_hab / 3.0) ** 1.5

    return round(0.65 * level_score + 0.35 * habit_score, 4)


def _score_work_schedule(a: dict[str, Any], b: dict[str, Any]) -> float:
    mode_a = _norm_str(a.get("work_mode", "office"))
    mode_b = _norm_str(b.get("work_mode", "office"))
    pair = frozenset({mode_a, mode_b})

    if mode_a == "wfh" and mode_b == "wfh":
        base = 0.72  # Shared-space pressure when both work from home all day
    elif pair in (frozenset({"wfh", "office"}), frozenset({"wfh", "student"})):
        base = 1.0  # Complementary space usage
    elif pair in (frozenset({"wfh", "hybrid"}),):
        base = 0.85
    elif mode_a == mode_b:
        start_diff = circular_hour_diff(int(a.get("work_start_hour", 9)), int(b.get("work_start_hour", 9)))
        base = 0.95 if start_diff <= 2 else 0.90
    else:
        base = 0.90

    return round(base, 4)


def _score_diet(a: dict[str, Any], b: dict[str, Any]) -> float:
    d_a = _norm_str(a.get("diet", "vegetarian"))
    d_b = _norm_str(b.get("diet", "vegetarian"))
    return _DIET_COMPAT.get(frozenset({d_a, d_b}), 0.65)


def _score_noise_and_guests(a: dict[str, Any], b: dict[str, Any]) -> float:
    n_a = int(a.get("noise_level", 3))
    n_b = int(b.get("noise_level", 3))
    noise_score = 1.0 - (abs(n_a - n_b) / 4.0) ** 1.3

    g_a = _GUEST_ORDER.get(_norm_str(a.get("guests_frequency", "rarely")), 1)
    g_b = _GUEST_ORDER.get(_norm_str(b.get("guests_frequency", "rarely")), 1)
    guests_score = 1.0 - (abs(g_a - g_b) / 3.0) ** 1.3

    return round(0.55 * noise_score + 0.45 * guests_score, 4)


def _score_social_style(a: dict[str, Any], b: dict[str, Any]) -> float:
    s_a = _norm_str(a.get("social_style", "balanced"))
    s_b = _norm_str(b.get("social_style", "balanced"))
    return _SOCIAL_COMPAT.get(frozenset({s_a, s_b}), 0.80)


def _score_budget(a: dict[str, Any], b: dict[str, Any]) -> float:
    a_min, a_max = int(a.get("budget_min", 0)), int(a.get("budget_max", 0))
    b_min, b_max = int(b.get("budget_min", 0)), int(b.get("budget_max", 0))
    overlap = max(0, min(a_max, b_max) - max(a_min, b_min))
    union = max(a_max, b_max) - min(a_min, b_min)
    if union == 0:
        return 1.0
    if overlap == 0:
        return 0.25  # Boundary-point touch
    return round(overlap / union, 4)


def _score_move_in(a: dict[str, Any], b: dict[str, Any]) -> float:
    t_a = _norm_str(a.get("move_in_timeframe", "flexible"))
    t_b = _norm_str(b.get("move_in_timeframe", "flexible"))
    if t_a == "flexible" and t_b == "flexible":
        return 1.0
    if t_a == "flexible" or t_b == "flexible":
        return 0.90
    idx_a = _MOVE_IN_ORDER.get(t_a, 1)
    idx_b = _MOVE_IN_ORDER.get(t_b, 1)
    return round(max(0.0, 1.0 - 0.35 * abs(idx_a - idx_b)), 4)


def _build_insights(
    a: dict[str, Any],
    b: dict[str, Any],
    scores: dict[str, float],
    light_sleeper_penalty: bool,
) -> tuple[list[str], list[str]]:
    """Generate up to 3 strengths and up to 3 friction points deterministically."""
    strengths: list[tuple[float, str]] = []
    frictions: list[tuple[float, str]] = []

    sleep_diff = circular_hour_diff(int(a.get("sleep_hour", 23)), int(b.get("sleep_hour", 23)))
    if sleep_diff <= 1:
        strengths.append((scores["sleep"] * 20, "Both go to bed within an hour of each other"))
    elif scores["sleep"] >= 0.75:
        strengths.append((scores["sleep"] * 18, "Compatible sleep schedules"))

    if light_sleeper_penalty:
        frictions.append((18.0, "One light sleeper paired with a significantly later bedtime"))
    elif sleep_diff >= 3:
        frictions.append((15.0 * (1 - scores["sleep"]), f"Sleep schedules differ by {sleep_diff} hours"))

    clean_diff = abs(int(a.get("cleanliness_level", 3)) - int(b.get("cleanliness_level", 3)))
    if clean_diff == 0 and a.get("cleaning_habit") == b.get("cleaning_habit"):
        strengths.append((20.0, "Identical cleanliness standards and cleaning cadence"))
    elif scores["cleanliness"] >= 0.80:
        strengths.append((scores["cleanliness"] * 17, "Aligned cleanliness expectations"))
    elif clean_diff >= 2:
        frictions.append((19.0 * (1 - scores["cleanliness"]), f"Cleanliness ratings differ by {clean_diff} points"))

    m_a, m_b = _norm_str(a.get("work_mode")), _norm_str(b.get("work_mode"))
    if m_a == "wfh" and m_b == "wfh":
        frictions.append((8.0, "Both work from home all day (shared daytime space)"))
    elif frozenset({m_a, m_b}) in (frozenset({"wfh", "office"}), frozenset({"wfh", "student"})):
        strengths.append((10.0, "Complementary work-from-home and outside schedules"))

    if _norm_str(a.get("diet")) == _norm_str(b.get("diet")):
        strengths.append((10.0, f"Same dietary preference ({_norm_str(a.get('diet')).replace('_', '-')})"))
    elif scores["diet"] <= 0.50:
        frictions.append((7.0, "Different daily diets may require separate cooking routines"))

    if scores["noise_and_guests"] >= 0.85:
        strengths.append((15.0 * scores["noise_and_guests"], "Aligned expectations on noise and hosting guests"))
    elif scores["noise_and_guests"] <= 0.50:
        frictions.append((14.0 * (1 - scores["noise_and_guests"]), "Different noise tolerance or guest frequency"))

    if scores["budget"] >= 0.65:
        strengths.append((9.0 * scores["budget"], "Strong monthly rent budget overlap"))
    elif scores["budget"] <= 0.30:
        frictions.append((6.0, "Narrow overlap between monthly rent budgets"))

    if a.get("social_style") == b.get("social_style"):
        strengths.append((8.0, f"Shared {a.get('social_style')} social vibe at home"))
    elif frozenset({_norm_str(a.get("social_style")), _norm_str(b.get("social_style"))}) == frozenset({"introvert", "extrovert"}):
        frictions.append((6.5, "Introvert-extrovert contrast in home social energy"))

    if bool(a.get("shares_groceries")) and bool(b.get("shares_groceries")):
        strengths.append((7.5, "Both open to sharing groceries or cooking"))

    strengths.sort(key=lambda item: item[0], reverse=True)
    frictions.sort(key=lambda item: item[0], reverse=True)

    return [text for _, text in strengths[:3]], [text for _, text in frictions[:3]]


def template_explanation(candidate_name: str, total_score: int, strengths: list[str], frictions: list[str]) -> str:
    """Deterministic plain-English explanation fallback when Bedrock is off or unavailable."""
    parts = [f"You and {candidate_name} have a {total_score}/100 compatibility score."]
    if strengths:
        parts.append(f"Top alignment: {strengths[0].lower()}.")
    if frictions:
        parts.append(f"Worth discussing upfront: {frictions[0].lower()}.")
    else:
        parts.append("No major lifestyle friction points stood out in your preferences.")
    return " ".join(parts)


def score_pair(
    user_a: dict[str, Any],
    user_b: dict[str, Any],
    weights: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Evaluate compatibility between two profiles. Symmetric in (user_a, user_b)."""
    active_weights = weights or DEFAULT_WEIGHTS
    if sum(active_weights.values()) != 100:
        raise ValueError("Weights must sum to 100.")

    dealbreakers = check_hard_filters(user_a, user_b)
    if dealbreakers:
        return {
            "compatible": False,
            "dealbreakers": dealbreakers,
            "total_score": 0,
            "category_scores": {k: 0.0 for k in active_weights},
            "weighted_points": {k: 0.0 for k in active_weights},
            "strengths": [],
            "friction_points": dealbreakers[:3],
        }

    sleep_score, light_penalty = _score_sleep(user_a, user_b)
    category_scores = {
        "sleep": sleep_score,
        "cleanliness": _score_cleanliness(user_a, user_b),
        "work_schedule": _score_work_schedule(user_a, user_b),
        "diet": _score_diet(user_a, user_b),
        "noise_and_guests": _score_noise_and_guests(user_a, user_b),
        "social_style": _score_social_style(user_a, user_b),
        "budget": _score_budget(user_a, user_b),
        "move_in": _score_move_in(user_a, user_b),
    }

    weighted_points = {
        k: round(category_scores[k] * active_weights[k], 2)
        for k in active_weights
    }
    total_score = int(round(sum(weighted_points.values())))
    strengths, frictions = _build_insights(user_a, user_b, category_scores, light_penalty)

    return {
        "compatible": True,
        "dealbreakers": [],
        "total_score": total_score,
        "category_scores": category_scores,
        "weighted_points": weighted_points,
        "strengths": strengths,
        "friction_points": frictions,
    }


def find_top_matches(
    target_user: dict[str, Any],
    candidates: list[dict[str, Any]],
    limit: int = 5,
    weights: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Score all candidates against target_user, filter dealbreakers, and return top N."""
    target_id = target_user.get("user_id")
    matches: list[dict[str, Any]] = []

    for candidate in candidates:
        if candidate.get("user_id") == target_id:
            continue
        result = score_pair(target_user, candidate, weights=weights)
        if not result["compatible"]:
            continue
        matches.append(
            {
                "candidate": candidate,
                "total_score": result["total_score"],
                "category_scores": result["category_scores"],
                "weighted_points": result["weighted_points"],
                "strengths": result["strengths"],
                "friction_points": result["friction_points"],
                "explanation": template_explanation(
                    candidate.get("display_name", "this flatmate"),
                    result["total_score"],
                    result["strengths"],
                    result["friction_points"],
                ),
                "ai_generated": False,
            }
        )

    matches.sort(key=lambda m: (-m["total_score"], m["candidate"].get("user_id", "")))
    return matches[: max(1, limit)]


def summarize_city_dealbreakers(
    target_user: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> dict[str, int]:
    """Count hard-filter exclusion reasons among candidates in the same city."""
    target_id = target_user.get("user_id")
    target_city = _norm_str(target_user.get("city"))
    counts: dict[str, int] = {}
    for candidate in candidates:
        if candidate.get("user_id") == target_id:
            continue
        if _norm_str(candidate.get("city")) != target_city:
            continue
        for reason in check_hard_filters(target_user, candidate):
            counts[reason] = counts.get(reason, 0) + 1
    return counts
