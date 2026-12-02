/**
 * Results view: animated circular score rings, badges, insights, expandable explanation.
 */

import { DEFAULT_WEIGHTS } from "./matching.js";
import { escapeHtml, formatEnum, formatHour, formatInr } from "./utils.js";

const CATEGORY_LABELS = {
  sleep: "Sleep schedule",
  cleanliness: "Cleanliness",
  work_schedule: "Work schedule",
  diet: "Diet",
  noise_and_guests: "Noise & guests",
  social_style: "Social style",
  budget: "Budget overlap",
  move_in: "Move-in timing"
};

function scoreColorClass(score) {
  if (score >= 80) return "score-high";
  if (score >= 60) return "score-mid";
  return "score-low";
}

function renderScoreRing(score) {
  const r = 34;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - Math.max(0, Math.min(100, score)) / 100);
  const cls = scoreColorClass(score);
  return `
    <div
      class="score-ring-wrap ${cls}"
      role="progressbar"
      aria-label="Compatibility score ${score} out of 100"
      aria-valuemin="0"
      aria-valuemax="100"
      aria-valuenow="${score}"
    >
      <svg class="score-ring" viewBox="0 0 84 84" width="84" height="84" aria-hidden="true">
        <circle class="ring-bg" cx="42" cy="42" r="${r}" />
        <circle
          class="ring-fg"
          cx="42"
          cy="42"
          r="${r}"
          stroke-dasharray="${c.toFixed(2)}"
          stroke-dashoffset="${c.toFixed(2)}"
          data-target-offset="${offset.toFixed(2)}"
        />
      </svg>
      <div class="score-ring-text">
        <span class="score-num">${score}</span>
        <span class="score-cap">/100</span>
      </div>
    </div>
  `;
}

export function renderResultsSkeleton(container) {
  container.innerHTML = `
    <div class="results-header">
      <div>
        <h2>Finding your best flatmates...</h2>
        <p class="muted">Checking dealbreakers and scoring lifestyle compatibility</p>
      </div>
    </div>
    <div class="matches-grid">
      ${[1, 2, 3]
        .map(
          () => `
        <div class="card skeleton-card" aria-hidden="true">
          <div class="skeleton-line w-40"></div>
          <div class="skeleton-line w-70"></div>
          <div class="skeleton-line w-90"></div>
          <div class="skeleton-line w-60"></div>
        </div>
      `
        )
        .join("")}
    </div>
  `;
}

export function renderResults(container, { currentUser, matches, excludedSummary = {}, limit, onLimitChange, onCompare, onEditProfile }) {
  if (!currentUser) {
    container.innerHTML = `
      <div class="card empty-state">
        <h3>No active profile yet</h3>
        <p class="muted">Fill out the 5-step lifestyle questionnaire or pick a persona from the Demo Mode drawer to see ranked flatmate matches.</p>
        <div class="empty-actions">
          <a href="#profile" class="btn btn-primary">Create my profile</a>
          <button type="button" class="btn btn-secondary" data-open-demo>Open Demo Mode</button>
        </div>
      </div>
    `;
    return;
  }

  const cardsHtml = matches.length
    ? matches
        .map((match, idx) => {
          const c = match.candidate;
          const breakdownRows = Object.entries(DEFAULT_WEIGHTS)
            .map(([key, weight]) => {
              const catScore = Math.round((match.category_scores[key] ?? 0) * 100);
              const pts = match.weighted_points?.[key] ?? Math.round((catScore / 100) * weight);
              return `
                <div class="breakdown-row">
                  <div class="breakdown-meta">
                    <span>${escapeHtml(CATEGORY_LABELS[key] || key)}</span>
                    <span class="muted">${pts}/${weight} pts</span>
                  </div>
                  <div class="mini-bar-track">
                    <div class="mini-bar-fill" style="width: ${catScore}%"></div>
                  </div>
                </div>
              `;
            })
            .join("");

          const budgetText = c.budget_redacted
            ? "Budget hidden (privacy)"
            : `${formatInr(c.budget_min)} – ${formatInr(c.budget_max)}/mo`;

          return `
            <article class="card match-card" data-candidate-id="${escapeHtml(c.user_id)}">
              <div class="match-top">
                <div class="match-identity">
                  <div class="match-title-row">
                    <h3>${escapeHtml(c.display_name)}</h3>
                    <span class="badge badge-diet">${escapeHtml(formatEnum(c.diet))}</span>
                    ${c.strict_veg_kitchen ? `<span class="badge badge-veg">Strict veg kitchen</span>` : ""}
                  </div>
                  <p class="muted">${escapeHtml(c.age)} yrs · ${escapeHtml(c.city)}${c.area ? ` (${escapeHtml(c.area)})` : ""} · ${escapeHtml(budgetText)}</p>
                  <div class="tag-row">
                    <span class="tag">🛏️ Sleeps ${escapeHtml(formatHour(c.sleep_hour))}</span>
                    <span class="tag">💼 ${escapeHtml(formatEnum(c.work_mode))}</span>
                    <span class="tag">🧹 Clean ${escapeHtml(c.cleanliness_level)}/5</span>
                    <span class="tag">🐾 ${escapeHtml(formatEnum(c.pets))}</span>
                  </div>
                </div>
                ${renderScoreRing(match.total_score)}
              </div>

              ${c.bio ? `<p class="candidate-bio">“${escapeHtml(c.bio)}”</p>` : ""}

              <div class="insights-grid">
                <div class="insight-col">
                  <h4>Top Strengths</h4>
                  <ul>
                    ${
                      match.strengths.length
                        ? match.strengths.map((s) => `<li class="pos">${escapeHtml(s)}</li>`).join("")
                        : `<li class="muted">Baseline compatibility met</li>`
                    }
                  </ul>
                </div>
                <div class="insight-col">
                  <h4>Watch-outs</h4>
                  <ul>
                    ${
                      match.friction_points.length
                        ? match.friction_points.map((f) => `<li class="warn">${escapeHtml(f)}</li>`).join("")
                        : `<li class="muted">No notable friction points</li>`
                    }
                  </ul>
                </div>
              </div>

              <div class="why-box" id="why-box-${idx}" hidden>
                <div class="why-header">
                  <strong>Plain-English Summary</strong>
                  ${match.ai_generated ? `<span class="badge badge-ai">✨ AI-generated</span>` : `<span class="badge badge-rule">Rule-based</span>`}
                </div>
                <p class="why-text">${escapeHtml(match.explanation)}</p>
                <div class="breakdown-grid">${breakdownRows}</div>
              </div>

              <div class="match-actions">
                <button
                  type="button"
                  class="btn btn-ghost"
                  aria-expanded="false"
                  aria-controls="why-box-${idx}"
                  data-toggle-why="${idx}"
                >
                  Why this match? ▾
                </button>
                <button
                  type="button"
                  class="btn btn-secondary"
                  data-compare-id="${escapeHtml(c.user_id)}"
                >
                  Compare side-by-side →
                </button>
              </div>
            </article>
          `;
        })
        .join("")
    : `
      <div class="card empty-state">
        <h3>No dealbreaker-free matches found in ${escapeHtml(currentUser.city)}</h3>
        <p class="muted">Try widening your rent budget, relaxing strict dealbreakers, or loading the 25 sample users in Demo Mode.</p>
        ${
          Object.keys(excludedSummary).length
            ? `<div class="why-box" style="text-align:left;max-width:520px;margin:16px auto 0;">
                <strong>Why candidates in ${escapeHtml(currentUser.city)} were filtered out:</strong>
                <ul style="margin:8px 0 0;padding-left:18px;">
                  ${Object.entries(excludedSummary)
                    .sort((a, b) => b[1] - a[1])
                    .map(([reason, cnt]) => `<li>${escapeHtml(reason)}: <strong>${cnt}</strong> candidate${cnt === 1 ? "" : "s"}</li>`)
                    .join("")}
                </ul>
              </div>`
            : ""
        }
        <div class="empty-actions">
          <button type="button" class="btn btn-primary" id="edit-profile-empty">Adjust preferences</button>
          <button type="button" class="btn btn-secondary" data-open-demo>Load Demo Users</button>
        </div>
      </div>
    `;

  container.innerHTML = `
    <div class="results-header">
      <div>
        <h2>Matches for ${escapeHtml(currentUser.display_name)}</h2>
        <p class="muted">${escapeHtml(currentUser.city)} · ${matches.length} compatible flatmate${matches.length === 1 ? "" : "s"} ranked by explainable score</p>
      </div>
      <div class="results-controls">
        <label for="limit-select" class="sr-only">Number of matches</label>
        <select id="limit-select" aria-label="Number of matches to show">
          <option value="3" ${limit === 3 ? "selected" : ""}>Top 3</option>
          <option value="5" ${limit === 5 ? "selected" : ""}>Top 5</option>
          <option value="10" ${limit === 10 ? "selected" : ""}>Top 10</option>
        </select>
        <button type="button" class="btn btn-secondary" id="btn-edit-profile">Edit my profile</button>
      </div>
    </div>
    <div class="matches-grid">${cardsHtml}</div>
  `;

  // Animate circular score rings
  requestAnimationFrame(() => {
    container.querySelectorAll(".ring-fg").forEach((circle) => {
      const target = circle.getAttribute("data-target-offset");
      if (target !== null) circle.style.strokeDashoffset = target;
    });
  });

  container.querySelector("#limit-select")?.addEventListener("change", (e) => {
    onLimitChange(Number(e.target.value));
  });

  container.querySelector("#btn-edit-profile")?.addEventListener("click", onEditProfile);
  container.querySelector("#edit-profile-empty")?.addEventListener("click", onEditProfile);

  container.querySelectorAll("[data-toggle-why]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = btn.getAttribute("data-toggle-why");
      const box = container.querySelector(`#why-box-${idx}`);
      if (!box) return;
      const opening = box.hasAttribute("hidden");
      if (opening) {
        box.removeAttribute("hidden");
        btn.setAttribute("aria-expanded", "true");
        btn.textContent = "Hide breakdown ▴";
      } else {
        box.setAttribute("hidden", "");
        btn.setAttribute("aria-expanded", "false");
        btn.textContent = "Why this match? ▾";
      }
    });
  });

  container.querySelectorAll("[data-compare-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      onCompare(currentUser.user_id, btn.getAttribute("data-compare-id"));
    });
  });
}
