/**
 * Side-by-side comparison table and pure SVG 8-axis radar chart.
 */

import { escapeHtml, formatEnum, formatHour, formatInr } from "./utils.js";

const RADAR_AXES = [
  { label: "Late Sleep", get: (u) => (((Number(u.sleep_hour ?? 23) - 18 + 24) % 24) / 14) },
  { label: "Cleanliness", get: (u) => (Number(u.cleanliness_level ?? 3) / 5) },
  { label: "WFH / Home", get: (u) => ({ wfh: 1.0, hybrid: 0.7, student: 0.45, office: 0.25 }[u.work_mode] ?? 0.5) },
  { label: "Veg Strictness", get: (u) => ({ vegan: 1.0, vegetarian: 0.85, eggetarian: 0.5, non_vegetarian: 0.2 }[u.diet] ?? 0.5) },
  { label: "Noise Level", get: (u) => (Number(u.noise_level ?? 3) / 5) },
  { label: "Guests", get: (u) => ({ never: 0.15, rarely: 0.4, sometimes: 0.7, often: 1.0 }[u.guests_frequency] ?? 0.5) },
  { label: "Extroversion", get: (u) => ({ introvert: 0.25, balanced: 0.6, extrovert: 1.0 }[u.social_style] ?? 0.6) },
  { label: "Budget Tier", get: (u) => Math.min(1, Number(u.budget_max ?? 20000) / 36000) }
];

function renderRadarSvg(userA, userB) {
  const width = 440;
  const height = 340;
  const cx = width / 2;
  const cy = height / 2;
  const maxR = 104;
  const levels = [0.25, 0.5, 0.75, 1.0];
  const n = RADAR_AXES.length;

  const pointAt = (idx, ratio) => {
    const angle = (Math.PI * 2 * idx) / n - Math.PI / 2;
    const clamped = Math.max(0.1, Math.min(1.0, ratio));
    return [cx + Math.cos(angle) * maxR * clamped, cy + Math.sin(angle) * maxR * clamped];
  };

  const gridPolys = levels
    .map((lvl) => {
      const pts = RADAR_AXES.map((_, i) => pointAt(i, lvl).map((v) => v.toFixed(1)).join(",")).join(" ");
      return `<polygon class="radar-grid" points="${pts}" />`;
    })
    .join("");

  const axisLines = RADAR_AXES.map((axis, i) => {
    const [x, y] = pointAt(i, 1.0);
    const [lx, ly] = pointAt(i, 1.24);
    const anchor = lx < cx - 8 ? "end" : lx > cx + 8 ? "start" : "middle";
    return `
      <line class="radar-axis" x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" />
      <text class="radar-label" x="${lx.toFixed(1)}" y="${(ly + 4).toFixed(1)}" text-anchor="${anchor}">${escapeHtml(axis.label)}</text>
    `;
  }).join("");

  const polyFor = (user, cls) => {
    const pts = RADAR_AXES.map((axis, i) => pointAt(i, axis.get(user)).map((v) => v.toFixed(1)).join(",")).join(" ");
    return `<polygon class="${cls}" points="${pts}" />`;
  };

  return `
    <div class="radar-wrap">
      <svg viewBox="0 0 ${width} ${height}" class="radar-svg" role="img" aria-label="Lifestyle radar comparison chart">
        ${gridPolys}
        ${axisLines}
        ${polyFor(userA, "radar-poly-a")}
        ${polyFor(userB, "radar-poly-b")}
      </svg>
      <div class="radar-legend">
        <span><i class="legend-dot dot-a"></i> ${escapeHtml(userA.display_name)}</span>
        <span><i class="legend-dot dot-b"></i> ${escapeHtml(userB.display_name)}</span>
      </div>
    </div>
  `;
}

export function renderCompare(container, { userA, userB, comparison, allProfiles, onSelectPair, onBack }) {
  const optionsHtml = (selectedId) =>
    allProfiles
      .map(
        (p) =>
          `<option value="${escapeHtml(p.user_id)}" ${p.user_id === selectedId ? "selected" : ""}>${escapeHtml(p.display_name)} (${escapeHtml(p.city)})</option>`
      )
      .join("");

  if (!userA || !userB || !comparison) {
    container.innerHTML = `
      <div class="card empty-state">
        <h3>Select two profiles to compare</h3>
        <p class="muted">Pick any two profiles below or click Compare from your match results.</p>
        <div class="compare-picker">
          <select id="cmp-a" aria-label="First profile">${optionsHtml(allProfiles[0]?.user_id)}</select>
          <span>vs</span>
          <select id="cmp-b" aria-label="Second profile">${optionsHtml(allProfiles[1]?.user_id)}</select>
          <button type="button" class="btn btn-primary" id="cmp-go">Compare</button>
        </div>
      </div>
    `;
    container.querySelector("#cmp-go")?.addEventListener("click", () => {
      onSelectPair(container.querySelector("#cmp-a").value, container.querySelector("#cmp-b").value);
    });
    return;
  }

  const fmtBudget = (u) =>
    u.budget_redacted ? "Hidden (privacy)" : `${formatInr(u.budget_min)} – ${formatInr(u.budget_max)}`;

  const rows = [
    ["City & Area", `${userA.city}${userA.area ? ` (${userA.area})` : ""}`, `${userB.city}${userB.area ? ` (${userB.area})` : ""}`, userA.city.toLowerCase() !== userB.city.toLowerCase()],
    ["Monthly Budget", fmtBudget(userA), fmtBudget(userB), false],
    ["Move-in", formatEnum(userA.move_in_timeframe), formatEnum(userB.move_in_timeframe), userA.move_in_timeframe !== userB.move_in_timeframe],
    ["Bedtime / Wake", `${formatHour(userA.sleep_hour)} / ${formatHour(userA.wake_hour)}`, `${formatHour(userB.sleep_hour)} / ${formatHour(userB.wake_hour)}`, userA.sleep_hour !== userB.sleep_hour],
    ["Light Sleeper", userA.light_sleeper ? "Yes" : "No", userB.light_sleeper ? "Yes" : "No", Boolean(userA.light_sleeper) !== Boolean(userB.light_sleeper)],
    ["Cleanliness", `${userA.cleanliness_level}/5 (${formatEnum(userA.cleaning_habit)})`, `${userB.cleanliness_level}/5 (${formatEnum(userB.cleaning_habit)})`, userA.cleanliness_level !== userB.cleanliness_level],
    ["Work Mode", `${formatEnum(userA.work_mode)} (${formatHour(userA.work_start_hour)}–${formatHour(userA.work_end_hour)})`, `${formatEnum(userB.work_mode)} (${formatHour(userB.work_start_hour)}–${formatHour(userB.work_end_hour)})`, userA.work_mode !== userB.work_mode],
    ["Diet", `${formatEnum(userA.diet)}${userA.strict_veg_kitchen ? " · Strict veg" : ""}`, `${formatEnum(userB.diet)}${userB.strict_veg_kitchen ? " · Strict veg" : ""}`, userA.diet !== userB.diet],
    ["Smoking / Drinking", `${formatEnum(userA.smoking)} / ${formatEnum(userA.drinking)}`, `${formatEnum(userB.smoking)} / ${formatEnum(userB.drinking)}`, userA.smoking !== userB.smoking || userA.drinking !== userB.drinking],
    ["Noise & Guests", `Noise ${userA.noise_level}/5 · ${formatEnum(userA.guests_frequency)}`, `Noise ${userB.noise_level}/5 · ${formatEnum(userB.guests_frequency)}`, userA.noise_level !== userB.noise_level || userA.guests_frequency !== userB.guests_frequency],
    ["Social & Pets", `${formatEnum(userA.social_style)} · ${formatEnum(userA.pets)}`, `${formatEnum(userB.social_style)} · ${formatEnum(userB.pets)}`, userA.social_style !== userB.social_style || userA.pets !== userB.pets]
  ];

  container.innerHTML = `
    <div class="results-header">
      <div>
        <h2>Side-by-Side Comparison</h2>
        <p class="muted">
          ${comparison.compatible ? `Overall compatibility: <strong>${comparison.total_score}/100</strong>` : `<span class="warn">Dealbreaker conflict: ${escapeHtml(comparison.dealbreakers.join(", "))}</span>`}
        </p>
      </div>
      <div class="compare-picker">
        <select id="cmp-a" aria-label="First profile">${optionsHtml(userA.user_id)}</select>
        <span>vs</span>
        <select id="cmp-b" aria-label="Second profile">${optionsHtml(userB.user_id)}</select>
        <button type="button" class="btn btn-secondary" id="cmp-go">Update</button>
        <button type="button" class="btn btn-ghost" id="cmp-back">← Back to matches</button>
      </div>
    </div>

    <div class="compare-layout">
      <div class="card">
        <h3>Lifestyle Profile Shape</h3>
        <p class="muted">Compare routines and preferences visually across 8 dimensions.</p>
        ${renderRadarSvg(userA, userB)}
      </div>

      <div class="card table-card">
        <h3>Attribute Breakdown</h3>
        <table class="compare-table">
          <thead>
            <tr>
              <th>Category</th>
              <th>${escapeHtml(userA.display_name)}</th>
              <th>${escapeHtml(userB.display_name)}</th>
            </tr>
          </thead>
          <tbody>
            ${rows
              .map(
                ([label, valA, valB, diff]) => `
              <tr class="${diff ? "row-diff" : ""}">
                <th>${escapeHtml(label)}</th>
                <td>${escapeHtml(valA)}</td>
                <td>${escapeHtml(valB)}</td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  container.querySelector("#cmp-go")?.addEventListener("click", () => {
    onSelectPair(container.querySelector("#cmp-a").value, container.querySelector("#cmp-b").value);
  });
  container.querySelector("#cmp-back")?.addEventListener("click", onBack);
}
