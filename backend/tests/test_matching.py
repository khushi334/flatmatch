"""Unit tests for the pure-Python matching engine (25+ tests)."""

from __future__ import annotations

from copy import deepcopy

import pytest

from matching.engine import (
    DEFAULT_WEIGHTS,
    check_hard_filters,
    circular_hour_diff,
    find_top_matches,
    score_pair,
)


def _base_profile(**overrides) -> dict:
    profile = {
        "user_id": "u-1",
        "display_name": "Aarav",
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
        "work_mode": "office",
        "work_start_hour": 9,
        "work_end_hour": 18,
        "diet": "vegetarian",
        "strict_veg_kitchen": False,
        "smoking": "never",
        "ok_with_smoker": False,
        "drinking": "never",
        "ok_with_drinking": True,
        "guests_frequency": "rarely",
        "noise_level": 2,
        "social_style": "balanced",
        "pets": "ok",
        "shares_groceries": True,
        "bio": "Quiet software engineer.",
    }
    profile.update(overrides)
    return profile


def test_weights_sum_to_100() -> None:
    assert sum(DEFAULT_WEIGHTS.values()) == 100


@pytest.mark.parametrize(
    ("h1", "h2", "expected"),
    [
        (23, 1, 2),
        (1, 23, 2),
        (0, 23, 1),
        (22, 2, 4),
        (12, 0, 12),
        (5, 5, 0),
    ],
)
def test_circular_hour_diff_around_midnight(h1: int, h2: int, expected: int) -> None:
    assert circular_hour_diff(h1, h2) == expected


def test_sleep_full_score_within_one_hour_across_midnight() -> None:
    a = _base_profile(user_id="a", sleep_hour=23)
    b = _base_profile(user_id="b", sleep_hour=0)
    res = score_pair(a, b)
    assert res["category_scores"]["sleep"] == 1.0


def test_sleep_drops_linearly_to_zero_at_five_hours() -> None:
    a = _base_profile(user_id="a", sleep_hour=22)
    b_3h = _base_profile(user_id="b", sleep_hour=1)  # diff = 3h -> 1 - (3-1)/4 = 0.5
    b_5h = _base_profile(user_id="c", sleep_hour=3)  # diff = 5h -> 0.0
    assert score_pair(a, b_3h)["category_scores"]["sleep"] == 0.5
    assert score_pair(a, b_5h)["category_scores"]["sleep"] == 0.0


def test_light_sleeper_penalty_when_other_sleeps_much_later() -> None:
    early_light = _base_profile(user_id="a", sleep_hour=22, light_sleeper=True)
    early_heavy = _base_profile(user_id="b", sleep_hour=22, light_sleeper=False)
    late_night = _base_profile(user_id="c", sleep_hour=1, light_sleeper=False)

    score_with_light = score_pair(early_light, late_night)["category_scores"]["sleep"]
    score_without_light = score_pair(early_heavy, late_night)["category_scores"]["sleep"]
    assert score_with_light < score_without_light


def test_hard_filter_city_differs() -> None:
    a = _base_profile(city="Bengaluru")
    b = _base_profile(city="Mumbai")
    reasons = check_hard_filters(a, b)
    assert "Different cities" in reasons
    assert score_pair(a, b)["compatible"] is False


def test_hard_filter_city_case_insensitive_match() -> None:
    a = _base_profile(city="  bengaluru ")
    b = _base_profile(city="Bengaluru")
    assert check_hard_filters(a, b) == []


def test_hard_filter_budget_no_overlap() -> None:
    a = _base_profile(budget_min=10000, budget_max=14000)
    b = _base_profile(budget_min=15000, budget_max=22000)
    assert "Budget ranges do not overlap" in check_hard_filters(a, b)


def test_hard_filter_gender_preference_either_way() -> None:
    a = _base_profile(gender="female", gender_preference="same")
    b = _base_profile(gender="male", gender_preference="any")
    assert "Gender preference conflict" in check_hard_filters(a, b)
    assert "Gender preference conflict" in check_hard_filters(b, a)


def test_hard_filter_gender_same_allows_matching_gender() -> None:
    a = _base_profile(gender="female", gender_preference="same")
    b = _base_profile(gender="female", gender_preference="any")
    assert check_hard_filters(a, b) == []


def test_hard_filter_strict_veg_kitchen_blocks_non_veg_and_egg() -> None:
    veg_strict = _base_profile(diet="vegetarian", strict_veg_kitchen=True)
    non_veg = _base_profile(diet="non_vegetarian", strict_veg_kitchen=False)
    egg = _base_profile(diet="eggetarian", strict_veg_kitchen=False)
    vegan = _base_profile(diet="vegan", strict_veg_kitchen=False)

    assert "Strict vegetarian-only kitchen requirement conflict" in check_hard_filters(veg_strict, non_veg)
    assert "Strict vegetarian-only kitchen requirement conflict" in check_hard_filters(veg_strict, egg)
    assert check_hard_filters(veg_strict, vegan) == []


def test_hard_filter_smoking_conflict() -> None:
    smoker = _base_profile(smoking="sometimes", ok_with_smoker=True)
    non_smoker_strict = _base_profile(smoking="never", ok_with_smoker=False)
    assert "Smoking preference conflict" in check_hard_filters(smoker, non_smoker_strict)


def test_hard_filter_drinking_conflict() -> None:
    drinker = _base_profile(drinking="social", ok_with_drinking=True)
    no_drink_at_home = _base_profile(drinking="never", ok_with_drinking=False)
    assert "Drinking-at-home preference conflict" in check_hard_filters(drinker, no_drink_at_home)


def test_hard_filter_pets_conflict() -> None:
    has_pet = _base_profile(pets="have")
    no_pets = _base_profile(pets="not_ok")
    ok_pets = _base_profile(pets="ok")
    assert "Pet preference conflict" in check_hard_filters(has_pet, no_pets)
    assert check_hard_filters(has_pet, ok_pets) == []


def test_scoring_is_strictly_symmetric_across_diverse_pairs() -> None:
    pairs = [
        (
            _base_profile(user_id="1", sleep_hour=23, light_sleeper=True, cleanliness_level=5, work_mode="wfh"),
            _base_profile(user_id="2", sleep_hour=2, light_sleeper=False, cleanliness_level=3, work_mode="office", diet="vegan"),
        ),
        (
            _base_profile(user_id="3", budget_min=10000, budget_max=18000, social_style="introvert", noise_level=1, guests_frequency="never"),
            _base_profile(user_id="4", budget_min=15000, budget_max=25000, social_style="extrovert", noise_level=4, guests_frequency="often"),
        ),
        (
            _base_profile(user_id="5", diet="non_vegetarian", smoking="regularly", ok_with_smoker=True, move_in_timeframe="immediate"),
            _base_profile(user_id="6", diet="eggetarian", smoking="never", ok_with_smoker=True, move_in_timeframe="flexible"),
        ),
    ]
    for a, b in pairs:
        ab = score_pair(a, b)
        ba = score_pair(b, a)
        assert ab["total_score"] == ba["total_score"]
        assert ab["category_scores"] == ba["category_scores"]
        assert ab["weighted_points"] == ba["weighted_points"]


def test_cleanliness_penalizes_large_gaps_more_than_small() -> None:
    base = _base_profile(cleanliness_level=5, cleaning_habit="daily")
    one_off = _base_profile(cleanliness_level=4, cleaning_habit="daily")
    three_off = _base_profile(cleanliness_level=2, cleaning_habit="daily")
    s0 = score_pair(base, base)["category_scores"]["cleanliness"]
    s1 = score_pair(base, one_off)["category_scores"]["cleanliness"]
    s3 = score_pair(base, three_off)["category_scores"]["cleanliness"]
    assert (s0 - s1) < ((s0 - s3) / 3.0)


def test_work_schedule_both_wfh_penalized_vs_wfh_office() -> None:
    wfh1 = _base_profile(user_id="1", work_mode="wfh")
    wfh2 = _base_profile(user_id="2", work_mode="wfh")
    office = _base_profile(user_id="3", work_mode="office")
    assert score_pair(wfh1, wfh2)["category_scores"]["work_schedule"] < score_pair(wfh1, office)["category_scores"]["work_schedule"]


def test_budget_boundary_touch_and_identical_range() -> None:
    a = _base_profile(budget_min=10000, budget_max=15000)
    b_touch = _base_profile(budget_min=15000, budget_max=20000)
    b_exact = _base_profile(budget_min=10000, budget_max=15000)
    b_point = _base_profile(budget_min=15000, budget_max=15000)

    assert score_pair(a, b_touch)["category_scores"]["budget"] == 0.25
    assert score_pair(a, b_exact)["category_scores"]["budget"] == 1.0
    assert score_pair(b_point, b_point)["category_scores"]["budget"] == 1.0


def test_missing_optional_fields_edge_case() -> None:
    minimal_a = {
        "user_id": "m1",
        "display_name": "Minimal One",
        "city": "Pune",
        "budget_min": 10000,
        "budget_max": 15000,
        "diet": "vegetarian",
    }
    minimal_b = deepcopy(minimal_a)
    minimal_b["user_id"] = "m2"
    minimal_b["display_name"] = "Minimal Two"
    result = score_pair(minimal_a, minimal_b)
    assert result["compatible"] is True
    assert 0 <= result["total_score"] <= 100


def test_insights_capped_at_three_each() -> None:
    a = _base_profile(user_id="a", shares_groceries=True)
    b = _base_profile(user_id="b", shares_groceries=True)
    res = score_pair(a, b)
    assert len(res["strengths"]) <= 3
    assert len(res["friction_points"]) <= 3
    assert len(res["strengths"]) >= 1


def test_find_top_matches_excludes_self_filters_dealbreakers_and_respects_limit() -> None:
    target = _base_profile(user_id="target", city="Bengaluru")
    candidates = [
        target,
        _base_profile(user_id="c1", display_name="Best Match", sleep_hour=23),
        _base_profile(user_id="c2", display_name="Different City", city="Delhi"),
        _base_profile(user_id="c3", display_name="Good Match", sleep_hour=1, cleanliness_level=3),
        _base_profile(user_id="c4", display_name="Okay Match", sleep_hour=3, cleanliness_level=2, social_style="extrovert"),
    ]
    top_2 = find_top_matches(target, candidates, limit=2)
    assert len(top_2) == 2
    ids = [m["candidate"]["user_id"] for m in top_2]
    assert "target" not in ids
    assert "c2" not in ids
    assert top_2[0]["total_score"] >= top_2[1]["total_score"]
    assert ids[0] == "c1"


def test_custom_weights_must_sum_to_100() -> None:
    a = _base_profile()
    b = _base_profile()
    bad_weights = {**DEFAULT_WEIGHTS, "sleep": 50}
    with pytest.raises(ValueError):
        score_pair(a, b, weights=bad_weights)
