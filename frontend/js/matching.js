/**
 * Exact JavaScript port of backend/src/matching/engine.py for offline Mock Mode.
 */

export const DEFAULT_WEIGHTS = {
  sleep: 20,
  cleanliness: 20,
  work_schedule: 10,
  diet: 10,
  noise_and_guests: 15,
  social_style: 10,
  budget: 10,
  move_in: 5
};

const HABIT_ORDER = { rarely: 0, weekly: 1, few_times_a_week: 2, daily: 3 };
const GUEST_ORDER = { never: 0, rarely: 1, sometimes: 2, often: 3 };
const MOVE_IN_ORDER = { immediate: 0, within_1_month: 1, "1_to_3_months": 2 };

function pairKey(a, b) {
  return [a, b].sort().join("|");
}

const DIET_COMPAT = {
  "vegetarian|vegetarian": 1.0,
  "vegan|vegan": 1.0,
  "eggetarian|eggetarian": 1.0,
  "non_vegetarian|non_vegetarian": 1.0,
  "vegan|vegetarian": 0.85,
  "eggetarian|vegetarian": 0.70,
  "eggetarian|vegan": 0.60,
  "eggetarian|non_vegetarian": 0.75,
  "non_vegetarian|vegetarian": 0.50,
  "non_vegetarian|vegan": 0.40
};

const SOCIAL_COMPAT = {
  "introvert|introvert": 1.0,
  "balanced|balanced": 1.0,
  "extrovert|extrovert": 1.0,
  "balanced|introvert": 0.85,
  "balanced|extrovert": 0.85,
  "extrovert|introvert": 0.55
};

export function circularHourDiff(h1, h2) {
  const a = ((Number(h1) % 24) + 24) % 24;
  const b = ((Number(h2) % 24) + 24) % 24;
  const diff = Math.abs(a - b);
  return Math.min(diff, 24 - diff);
}

function eveningOrder(hour) {
  return (((Number(hour) - 18) % 24) + 24) % 24;
}

function normStr(val) {
  return String(val ?? "").trim().toLowerCase();
}

export function checkHardFilters(userA, userB) {
  const reasons = [];

  if (normStr(userA.city) !== normStr(userB.city)) {
    reasons.push("Different cities");
  }

  const aMin = Number(userA.budget_min || 0);
  const aMax = Number(userA.budget_max || 0);
  const bMin = Number(userB.budget_min || 0);
  const bMax = Number(userB.budget_max || 0);
  if (Math.max(aMin, bMin) > Math.min(aMax, bMax)) {
    reasons.push("Budget ranges do not overlap");
  }

  const aPref = normStr(userA.gender_preference || "any");
  const bPref = normStr(userB.gender_preference || "any");
  const aGen = normStr(userA.gender || "prefer_not_to_say");
  const bGen = normStr(userB.gender || "prefer_not_to_say");
  if (aPref === "same" || bPref === "same") {
    if (!aGen || aGen === "prefer_not_to_say" || !bGen || bGen === "prefer_not_to_say" || aGen !== bGen) {
      reasons.push("Gender preference conflict");
    }
  }

  const aStrict = Boolean(userA.strict_veg_kitchen);
  const bStrict = Boolean(userB.strict_veg_kitchen);
  const aDiet = normStr(userA.diet);
  const bDiet = normStr(userB.diet);
  const nonVegDiets = new Set(["non_vegetarian", "eggetarian"]);
  if ((aStrict && nonVegDiets.has(bDiet)) || (bStrict && nonVegDiets.has(aDiet))) {
    reasons.push("Strict vegetarian-only kitchen requirement conflict");
  }

  const aSmoke = normStr(userA.smoking || "never");
  const bSmoke = normStr(userB.smoking || "never");
  if ((aSmoke !== "never" && !userB.ok_with_smoker) || (bSmoke !== "never" && !userA.ok_with_smoker)) {
    reasons.push("Smoking preference conflict");
  }

  const aDrink = normStr(userA.drinking || "never");
  const bDrink = normStr(userB.drinking || "never");
  if ((aDrink !== "never" && !userB.ok_with_drinking) || (bDrink !== "never" && !userA.ok_with_drinking)) {
    reasons.push("Drinking-at-home preference conflict");
  }

  const aPets = normStr(userA.pets || "ok");
  const bPets = normStr(userB.pets || "ok");
  if ((aPets === "not_ok" && bPets === "have") || (bPets === "not_ok" && aPets === "have")) {
    reasons.push("Pet preference conflict");
  }

  return reasons;
}

function round4(val) {
  return Math.round(val * 10000) / 10000;
}

function scoreSleep(a, b) {
  const sA = Number(a.sleep_hour ?? 23);
  const sB = Number(b.sleep_hour ?? 23);
  const diff = circularHourDiff(sA, sB);
  let base = diff <= 1 ? 1.0 : diff >= 5 ? 0.0 : 1.0 - (diff - 1) / 4.0;

  const eA = eveningOrder(sA);
  const eB = eveningOrder(sB);
  const lightPenalty = (Boolean(a.light_sleeper) && eB - eA >= 2) || (Boolean(b.light_sleeper) && eA - eB >= 2);
  if (lightPenalty) {
    base = Math.max(0.0, base - 0.2);
  }
  return { score: round4(base), lightPenalty };
}

function scoreCleanliness(a, b) {
  const dLvl = Math.abs(Number(a.cleanliness_level ?? 3) - Number(b.cleanliness_level ?? 3));
  const levelScore = 1.0 - Math.pow(dLvl / 4.0, 1.5);
  const habA = HABIT_ORDER[normStr(a.cleaning_habit || "weekly")] ?? 1;
  const habB = HABIT_ORDER[normStr(b.cleaning_habit || "weekly")] ?? 1;
  const habitScore = 1.0 - Math.pow(Math.abs(habA - habB) / 3.0, 1.5);
  return round4(0.65 * levelScore + 0.35 * habitScore);
}

function scoreWorkSchedule(a, b) {
  const mA = normStr(a.work_mode || "office");
  const mB = normStr(b.work_mode || "office");
  const key = pairKey(mA, mB);
  let base = 0.9;
  if (mA === "wfh" && mB === "wfh") {
    base = 0.72;
  } else if (key === "office|wfh" || key === "student|wfh") {
    base = 1.0;
  } else if (key === "hybrid|wfh") {
    base = 0.85;
  } else if (mA === mB) {
    const startDiff = circularHourDiff(a.work_start_hour ?? 9, b.work_start_hour ?? 9);
    base = startDiff <= 2 ? 0.95 : 0.9;
  }
  return round4(base);
}

function scoreDiet(a, b) {
  const key = pairKey(normStr(a.diet || "vegetarian"), normStr(b.diet || "vegetarian"));
  return DIET_COMPAT[key] ?? 0.65;
}

function scoreNoiseAndGuests(a, b) {
  const noiseScore = 1.0 - Math.pow(Math.abs(Number(a.noise_level ?? 3) - Number(b.noise_level ?? 3)) / 4.0, 1.3);
  const gA = GUEST_ORDER[normStr(a.guests_frequency || "rarely")] ?? 1;
  const gB = GUEST_ORDER[normStr(b.guests_frequency || "rarely")] ?? 1;
  const guestsScore = 1.0 - Math.pow(Math.abs(gA - gB) / 3.0, 1.3);
  return round4(0.55 * noiseScore + 0.45 * guestsScore);
}

function scoreSocialStyle(a, b) {
  const key = pairKey(normStr(a.social_style || "balanced"), normStr(b.social_style || "balanced"));
  return SOCIAL_COMPAT[key] ?? 0.8;
}

function scoreBudget(a, b) {
  const aMin = Number(a.budget_min || 0);
  const aMax = Number(a.budget_max || 0);
  const bMin = Number(b.budget_min || 0);
  const bMax = Number(b.budget_max || 0);
  const overlap = Math.max(0, Math.min(aMax, bMax) - Math.max(aMin, bMin));
  const union = Math.max(aMax, bMax) - Math.min(aMin, bMin);
  if (union === 0) return 1.0;
  if (overlap === 0) return 0.25;
  return round4(overlap / union);
}

function scoreMoveIn(a, b) {
  const tA = normStr(a.move_in_timeframe || "flexible");
  const tB = normStr(b.move_in_timeframe || "flexible");
  if (tA === "flexible" && tB === "flexible") return 1.0;
  if (tA === "flexible" || tB === "flexible") return 0.9;
  const idxA = MOVE_IN_ORDER[tA] ?? 1;
  const idxB = MOVE_IN_ORDER[tB] ?? 1;
  return round4(Math.max(0.0, 1.0 - 0.35 * Math.abs(idxA - idxB)));
}

function buildInsights(a, b, scores, lightPenalty) {
  const strengths = [];
  const frictions = [];

  const sleepDiff = circularHourDiff(a.sleep_hour ?? 23, b.sleep_hour ?? 23);
  if (sleepDiff <= 1) {
    strengths.push([scores.sleep * 20, "Both go to bed within an hour of each other"]);
  } else if (scores.sleep >= 0.75) {
    strengths.push([scores.sleep * 18, "Compatible sleep schedules"]);
  }

  if (lightPenalty) {
    frictions.push([18.0, "One light sleeper paired with a significantly later bedtime"]);
  } else if (sleepDiff >= 3) {
    frictions.push([15.0 * (1 - scores.sleep), `Sleep schedules differ by ${sleepDiff} hours`]);
  }

  const cleanDiff = Math.abs(Number(a.cleanliness_level ?? 3) - Number(b.cleanliness_level ?? 3));
  if (cleanDiff === 0 && a.cleaning_habit === b.cleaning_habit) {
    strengths.push([20.0, "Identical cleanliness standards and cleaning cadence"]);
  } else if (scores.cleanliness >= 0.8) {
    strengths.push([scores.cleanliness * 17, "Aligned cleanliness expectations"]);
  } else if (cleanDiff >= 2) {
    frictions.push([19.0 * (1 - scores.cleanliness), `Cleanliness ratings differ by ${cleanDiff} points`]);
  }

  const mA = normStr(a.work_mode);
  const mB = normStr(b.work_mode);
  const mKey = pairKey(mA, mB);
  if (mA === "wfh" && mB === "wfh") {
    frictions.push([8.0, "Both work from home all day (shared daytime space)"]);
  } else if (mKey === "office|wfh" || mKey === "student|wfh") {
    strengths.push([10.0, "Complementary work-from-home and outside schedules"]);
  }

  if (normStr(a.diet) === normStr(b.diet)) {
    strengths.push([10.0, `Same dietary preference (${normStr(a.diet).replace("_", "-")})`]);
  } else if (scores.diet <= 0.5) {
    frictions.push([7.0, "Different daily diets may require separate cooking routines"]);
  }

  if (scores.noise_and_guests >= 0.85) {
    strengths.push([15.0 * scores.noise_and_guests, "Aligned expectations on noise and hosting guests"]);
  } else if (scores.noise_and_guests <= 0.5) {
    frictions.push([14.0 * (1 - scores.noise_and_guests), "Different noise tolerance or guest frequency"]);
  }

  if (scores.budget >= 0.65) {
    strengths.push([9.0 * scores.budget, "Strong monthly rent budget overlap"]);
  } else if (scores.budget <= 0.3) {
    frictions.push([6.0, "Narrow overlap between monthly rent budgets"]);
  }

  if (a.social_style === b.social_style) {
    strengths.push([8.0, `Shared ${a.social_style} social vibe at home`]);
  } else if (pairKey(normStr(a.social_style), normStr(b.social_style)) === "extrovert|introvert") {
    frictions.push([6.5, "Introvert-extrovert contrast in home social energy"]);
  }

  if (a.shares_groceries && b.shares_groceries) {
    strengths.push([7.5, "Both open to sharing groceries or cooking"]);
  }

  strengths.sort((x, y) => y[0] - x[0]);
  frictions.sort((x, y) => y[0] - x[0]);

  return {
    strengths: strengths.slice(0, 3).map((x) => x[1]),
    frictions: frictions.slice(0, 3).map((x) => x[1])
  };
}

export function templateExplanation(name, score, strengths, frictions) {
  const parts = [`You and ${name} have a ${score}/100 compatibility score.`];
  if (strengths.length) {
    parts.push(`Top alignment: ${strengths[0].toLowerCase()}.`);
  }
  if (frictions.length) {
    parts.push(`Worth discussing upfront: ${frictions[0].toLowerCase()}.`);
  } else {
    parts.push("No major lifestyle friction points stood out in your preferences.");
  }
  return parts.join(" ");
}

export function scorePair(userA, userB) {
  const dealbreakers = checkHardFilters(userA, userB);
  if (dealbreakers.length) {
    const emptyCats = Object.fromEntries(Object.keys(DEFAULT_WEIGHTS).map((k) => [k, 0]));
    return {
      compatible: false,
      dealbreakers,
      total_score: 0,
      category_scores: emptyCats,
      weighted_points: emptyCats,
      strengths: [],
      friction_points: dealbreakers.slice(0, 3),
      explanation: `Dealbreaker conflict: ${dealbreakers.join(", ")}.`
    };
  }

  const sleepRes = scoreSleep(userA, userB);
  const categoryScores = {
    sleep: sleepRes.score,
    cleanliness: scoreCleanliness(userA, userB),
    work_schedule: scoreWorkSchedule(userA, userB),
    diet: scoreDiet(userA, userB),
    noise_and_guests: scoreNoiseAndGuests(userA, userB),
    social_style: scoreSocialStyle(userA, userB),
    budget: scoreBudget(userA, userB),
    move_in: scoreMoveIn(userA, userB)
  };

  const weightedPoints = {};
  let sum = 0;
  for (const [key, weight] of Object.entries(DEFAULT_WEIGHTS)) {
    const pts = Math.round(categoryScores[key] * weight * 100) / 100;
    weightedPoints[key] = pts;
    sum += pts;
  }

  const totalScore = Math.round(sum);
  const { strengths, frictions } = buildInsights(userA, userB, categoryScores, sleepRes.lightPenalty);

  return {
    compatible: true,
    dealbreakers: [],
    total_score: totalScore,
    category_scores: categoryScores,
    weighted_points: weightedPoints,
    strengths,
    friction_points: frictions,
    explanation: templateExplanation(userB.display_name || "this flatmate", totalScore, strengths, frictions)
  };
}

export function findTopMatches(targetUser, candidates, limit = 5) {
  const matches = [];
  for (const cand of candidates) {
    if (cand.user_id === targetUser.user_id) continue;
    const res = scorePair(targetUser, cand);
    if (!res.compatible) continue;
    matches.push({
      candidate: cand,
      total_score: res.total_score,
      category_scores: res.category_scores,
      weighted_points: res.weighted_points,
      strengths: res.strengths,
      friction_points: res.friction_points,
      explanation: res.explanation,
      ai_generated: false
    });
  }
  matches.sort((a, b) => b.total_score - a.total_score || a.candidate.user_id.localeCompare(b.candidate.user_id));
  return matches.slice(0, Math.max(1, limit));
}

export function summarizeCityDealbreakers(targetUser, candidates) {
  const targetCity = normStr(targetUser.city);
  const counts = {};
  for (const cand of candidates) {
    if (cand.user_id === targetUser.user_id) continue;
    if (normStr(cand.city) !== targetCity) continue;
    for (const reason of checkHardFilters(targetUser, cand)) {
      counts[reason] = (counts[reason] || 0) + 1;
    }
  }
  return counts;
}
