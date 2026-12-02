/**
 * 5-step accessible profile questionnaire wizard (in-memory state only).
 */

import { escapeHtml, formatEnum, formatHour, formatInr } from "./utils.js";

const STEPS = [
  { id: "basics", label: "Basics" },
  { id: "routine", label: "Routine" },
  { id: "lifestyle", label: "Lifestyle" },
  { id: "social", label: "Social" },
  { id: "review", label: "Review" }
];

const CLEAN_LABELS = ["1 · Very relaxed", "2 · Casual", "3 · Moderate", "4 · Tidy", "5 · Spotless"];
const NOISE_LABELS = ["1 · Pin-drop quiet", "2 · Calm", "3 · Moderate", "4 · Lively", "5 · Very lively"];

export function createDefaultDraft() {
  return {
    user_id: "",
    display_name: "",
    age: 24,
    city: "Bengaluru",
    area: "Indiranagar",
    budget_min: 12000,
    budget_max: 20000,
    move_in_timeframe: "within_1_month",
    gender: "prefer_not_to_say",
    gender_preference: "any",
    sleep_hour: 23,
    wake_hour: 7,
    light_sleeper: false,
    cleanliness_level: 4,
    cleaning_habit: "few_times_a_week",
    work_mode: "hybrid",
    work_start_hour: 10,
    work_end_hour: 19,
    diet: "vegetarian",
    strict_veg_kitchen: false,
    smoking: "never",
    ok_with_smoker: false,
    drinking: "social",
    ok_with_drinking: true,
    guests_frequency: "sometimes",
    noise_level: 3,
    social_style: "balanced",
    pets: "ok",
    shares_groceries: true,
    bio: ""
  };
}

function hourOptionsHtml(selected) {
  let html = "";
  for (let h = 0; h < 24; h++) {
    html += `<option value="${h}" ${Number(selected) === h ? "selected" : ""}>${escapeHtml(formatHour(h))}</option>`;
  }
  return html;
}

function selectOptionsHtml(options, selected) {
  return options
    .map(
      (opt) =>
        `<option value="${escapeHtml(opt)}" ${selected === opt ? "selected" : ""}>${escapeHtml(formatEnum(opt))}</option>`
    )
    .join("");
}

function toggleSwitchHtml(id, label, checked, hint = "") {
  return `
    <div class="switch-row">
      <div>
        <label class="switch-label" for="${id}">${escapeHtml(label)}</label>
        ${hint ? `<p class="field-hint">${escapeHtml(hint)}</p>` : ""}
      </div>
      <button
        type="button"
        id="${id}"
        role="switch"
        aria-checked="${checked ? "true" : "false"}"
        class="toggle-switch ${checked ? "is-on" : ""}"
        data-toggle-field="${id}"
      >
        <span class="toggle-thumb"></span>
      </button>
    </div>
  `;
}

export function validateStep(stepIndex, draft) {
  const errors = {};
  if (stepIndex === 0) {
    if (!draft.display_name || draft.display_name.trim().length < 2) {
      errors.display_name = "Enter a display name (at least 2 characters).";
    }
    const age = Number(draft.age);
    if (!Number.isInteger(age) || age < 18 || age > 99) {
      errors.age = "Age must be between 18 and 99.";
    }
    if (!draft.city || draft.city.trim().length < 2) {
      errors.city = "Enter a city name (e.g. Bengaluru, Mumbai, Pune).";
    }
    const bMin = Number(draft.budget_min);
    const bMax = Number(draft.budget_max);
    if (!Number.isFinite(bMin) || bMin < 1000) {
      errors.budget_min = "Minimum budget must be at least ₹1,000.";
    }
    if (!Number.isFinite(bMax) || bMax < bMin) {
      errors.budget_max = "Maximum budget must be greater than or equal to minimum.";
    }
    if (draft.gender_preference === "same" && draft.gender === "prefer_not_to_say") {
      errors.gender = "Select your gender or set preference to 'Any' (we never infer gender).";
    }
  }
  if (stepIndex === 3) {
    if ((draft.bio || "").length > 300) {
      errors.bio = "Bio must be 300 characters or fewer.";
    }
  }
  return errors;
}

export class ProfileWizard {
  constructor(container, { onSubmit }) {
    this.container = container;
    this.onSubmit = onSubmit;
    this.step = 0;
    this.draft = createDefaultDraft();
    this.errors = {};
    this.submitting = false;
  }

  setDraft(profile) {
    this.draft = { ...createDefaultDraft(), ...profile };
    this.step = 0;
    this.errors = {};
    this.render();
  }

  readCurrentStepInputs() {
    const root = this.container;
    const getVal = (id) => root.querySelector(`#${id}`)?.value;
    if (this.step === 0) {
      this.draft.display_name = (getVal("display_name") || "").trim();
      this.draft.age = Number(getVal("age"));
      this.draft.city = (getVal("city") || "").trim();
      this.draft.area = (getVal("area") || "").trim();
      this.draft.budget_min = Number(getVal("budget_min"));
      this.draft.budget_max = Number(getVal("budget_max"));
      this.draft.move_in_timeframe = getVal("move_in_timeframe");
      this.draft.gender = getVal("gender");
      this.draft.gender_preference = getVal("gender_preference");
    } else if (this.step === 1) {
      this.draft.sleep_hour = Number(getVal("sleep_hour"));
      this.draft.wake_hour = Number(getVal("wake_hour"));
      this.draft.work_mode = getVal("work_mode");
      this.draft.work_start_hour = Number(getVal("work_start_hour"));
      this.draft.work_end_hour = Number(getVal("work_end_hour"));
    } else if (this.step === 2) {
      this.draft.cleanliness_level = Number(getVal("cleanliness_level"));
      this.draft.cleaning_habit = getVal("cleaning_habit");
      this.draft.diet = getVal("diet");
      this.draft.smoking = getVal("smoking");
      this.draft.drinking = getVal("drinking");
    } else if (this.step === 3) {
      this.draft.guests_frequency = getVal("guests_frequency");
      this.draft.noise_level = Number(getVal("noise_level"));
      this.draft.social_style = getVal("social_style");
      this.draft.pets = getVal("pets");
      this.draft.bio = (getVal("bio") || "").slice(0, 300);
    }
  }

  render() {
    const pct = Math.round(((this.step + 1) / STEPS.length) * 100);
    const d = this.draft;

    const stepsNav = STEPS.map((s, idx) => {
      const state = idx === this.step ? "is-active" : idx < this.step ? "is-done" : "";
      return `
        <button
          type="button"
          class="wizard-step-pill ${state}"
          data-jump-step="${idx}"
          ${idx === this.step ? 'aria-current="step"' : ""}
        >
          <span class="step-num">${idx + 1}</span>
          <span>${s.label}</span>
        </button>
      `;
    }).join("");

    let bodyHtml = "";
    if (this.step === 0) {
      bodyHtml = `
        <div class="form-grid">
          <div class="field">
            <label for="display_name">Display name *</label>
            <input id="display_name" type="text" maxlength="60" value="${escapeHtml(d.display_name)}" placeholder="e.g. Aarav Sharma" required />
            ${this.errors.display_name ? `<p class="field-error">${escapeHtml(this.errors.display_name)}</p>` : ""}
          </div>
          <div class="field">
            <label for="age">Age *</label>
            <input id="age" type="number" min="18" max="99" value="${escapeHtml(d.age)}" required />
            ${this.errors.age ? `<p class="field-error">${escapeHtml(this.errors.age)}</p>` : ""}
          </div>
          <div class="field">
            <label for="city">City *</label>
            <input id="city" type="text" list="city-suggestions" maxlength="60" value="${escapeHtml(d.city)}" placeholder="e.g. Bengaluru" required />
            <datalist id="city-suggestions">
              <option value="Bengaluru"></option>
              <option value="Mumbai"></option>
              <option value="Pune"></option>
              <option value="Hyderabad"></option>
              <option value="Delhi NCR"></option>
              <option value="Chennai"></option>
            </datalist>
            ${this.errors.city ? `<p class="field-error">${escapeHtml(this.errors.city)}</p>` : ""}
          </div>
          <div class="field">
            <label for="area">Preferred area / neighborhood</label>
            <input id="area" type="text" maxlength="60" value="${escapeHtml(d.area)}" placeholder="e.g. Indiranagar" />
          </div>
          <div class="field">
            <label for="budget_min">Min monthly rent (₹) *</label>
            <input id="budget_min" type="number" min="1000" max="500000" step="500" value="${escapeHtml(d.budget_min)}" required />
            ${this.errors.budget_min ? `<p class="field-error">${escapeHtml(this.errors.budget_min)}</p>` : ""}
          </div>
          <div class="field">
            <label for="budget_max">Max monthly rent (₹) *</label>
            <input id="budget_max" type="number" min="1000" max="500000" step="500" value="${escapeHtml(d.budget_max)}" required />
            ${this.errors.budget_max ? `<p class="field-error">${escapeHtml(this.errors.budget_max)}</p>` : ""}
          </div>
          <div class="field">
            <label for="move_in_timeframe">Move-in timeframe</label>
            <select id="move_in_timeframe">
              ${selectOptionsHtml(["immediate", "within_1_month", "1_to_3_months", "flexible"], d.move_in_timeframe)}
            </select>
          </div>
          <div class="field">
            <label for="gender_preference">Flatmate gender preference</label>
            <select id="gender_preference">
              ${selectOptionsHtml(["any", "same"], d.gender_preference)}
            </select>
          </div>
          <div class="field field-full">
            <label for="gender">Your gender (optional unless choosing "Same gender only")</label>
            <select id="gender">
              ${selectOptionsHtml(["prefer_not_to_say", "female", "male", "non_binary"], d.gender)}
            </select>
            ${this.errors.gender ? `<p class="field-error">${escapeHtml(this.errors.gender)}</p>` : ""}
          </div>
        </div>
      `;
    } else if (this.step === 1) {
      bodyHtml = `
        <div class="form-grid">
          <div class="field">
            <label for="sleep_hour">Usual bedtime</label>
            <select id="sleep_hour">${hourOptionsHtml(d.sleep_hour)}</select>
          </div>
          <div class="field">
            <label for="wake_hour">Usual wake-up time</label>
            <select id="wake_hour">${hourOptionsHtml(d.wake_hour)}</select>
          </div>
          <div class="field field-full">
            ${toggleSwitchHtml("light_sleeper", "I am a light sleeper", d.light_sleeper, "Adds a gentle compatibility penalty if a flatmate sleeps much later.")}
          </div>
          <div class="field">
            <label for="work_mode">Work / study mode</label>
            <select id="work_mode">
              ${selectOptionsHtml(["office", "wfh", "hybrid", "student"], d.work_mode)}
            </select>
          </div>
          <div class="field">
            <label for="work_start_hour">Typical work / class start</label>
            <select id="work_start_hour">${hourOptionsHtml(d.work_start_hour)}</select>
          </div>
          <div class="field">
            <label for="work_end_hour">Typical work / class end</label>
            <select id="work_end_hour">${hourOptionsHtml(d.work_end_hour)}</select>
          </div>
        </div>
      `;
    } else if (this.step === 2) {
      bodyHtml = `
        <div class="form-grid">
          <div class="field field-full">
            <div class="slider-header">
              <label for="cleanliness_level">Cleanliness level (1–5)</label>
              <span class="slider-badge" id="cleanliness_level_badge">${escapeHtml(CLEAN_LABELS[d.cleanliness_level - 1])}</span>
            </div>
            <input id="cleanliness_level" type="range" min="1" max="5" step="1" value="${escapeHtml(d.cleanliness_level)}" />
          </div>
          <div class="field">
            <label for="cleaning_habit">Cleaning cadence</label>
            <select id="cleaning_habit">
              ${selectOptionsHtml(["daily", "few_times_a_week", "weekly", "rarely"], d.cleaning_habit)}
            </select>
          </div>
          <div class="field">
            <label for="diet">Dietary preference</label>
            <select id="diet">
              ${selectOptionsHtml(["vegetarian", "eggetarian", "non_vegetarian", "vegan"], d.diet)}
            </select>
          </div>
          <div class="field field-full">
            ${toggleSwitchHtml("strict_veg_kitchen", "Must have a vegetarian-only kitchen", d.strict_veg_kitchen, "Dealbreaker filter: excludes eggetarian and non-vegetarian flatmates.")}
          </div>
          <div class="field">
            <label for="smoking">Smoking</label>
            <select id="smoking">
              ${selectOptionsHtml(["never", "sometimes", "regularly"], d.smoking)}
            </select>
          </div>
          <div class="field">
            <label for="drinking">Drinking at home</label>
            <select id="drinking">
              ${selectOptionsHtml(["never", "social", "regularly"], d.drinking)}
            </select>
          </div>
          <div class="field field-full">
            ${toggleSwitchHtml("ok_with_smoker", "OK with a smoker flatmate", d.ok_with_smoker)}
            ${toggleSwitchHtml("ok_with_drinking", "OK with drinking at home", d.ok_with_drinking)}
          </div>
        </div>
      `;
    } else if (this.step === 3) {
      const bioLen = (d.bio || "").length;
      bodyHtml = `
        <div class="form-grid">
          <div class="field">
            <label for="guests_frequency">Friends / guests over</label>
            <select id="guests_frequency">
              ${selectOptionsHtml(["never", "rarely", "sometimes", "often"], d.guests_frequency)}
            </select>
          </div>
          <div class="field">
            <label for="social_style">Home social style</label>
            <select id="social_style">
              ${selectOptionsHtml(["introvert", "balanced", "extrovert"], d.social_style)}
            </select>
          </div>
          <div class="field field-full">
            <div class="slider-header">
              <label for="noise_level">Home noise tolerance (1–5)</label>
              <span class="slider-badge" id="noise_level_badge">${escapeHtml(NOISE_LABELS[d.noise_level - 1])}</span>
            </div>
            <input id="noise_level" type="range" min="1" max="5" step="1" value="${escapeHtml(d.noise_level)}" />
          </div>
          <div class="field">
            <label for="pets">Pets</label>
            <select id="pets">
              ${selectOptionsHtml(["have", "ok", "not_ok"], d.pets)}
            </select>
          </div>
          <div class="field field-full">
            ${toggleSwitchHtml("shares_groceries", "Open to sharing groceries / cooking basics", d.shares_groceries)}
          </div>
          <div class="field field-full">
            <div class="slider-header">
              <label for="bio">Short bio (optional, max 300 chars)</label>
              <span class="char-counter" id="bio-counter">${bioLen} / 300</span>
            </div>
            <textarea id="bio" rows="3" maxlength="300" placeholder="Weekend habits, work setup, hobbies...">${escapeHtml(d.bio)}</textarea>
            ${this.errors.bio ? `<p class="field-error">${escapeHtml(this.errors.bio)}</p>` : ""}
          </div>
        </div>
      `;
    } else {
      bodyHtml = `
        <div class="review-grid">
          <div class="review-card">
            <h4>Basics &amp; Budget</h4>
            <p><strong>${escapeHtml(d.display_name)}</strong> (${escapeHtml(d.age)}) · ${escapeHtml(d.city)}${d.area ? `, ${escapeHtml(d.area)}` : ""}</p>
            <p>${escapeHtml(formatInr(d.budget_min))} – ${escapeHtml(formatInr(d.budget_max))}/mo · Move-in: ${escapeHtml(formatEnum(d.move_in_timeframe))}</p>
            <p>Gender preference: ${escapeHtml(formatEnum(d.gender_preference))}</p>
          </div>
          <div class="review-card">
            <h4>Sleep &amp; Work</h4>
            <p>Sleep ${escapeHtml(formatHour(d.sleep_hour))} · Wake ${escapeHtml(formatHour(d.wake_hour))} ${d.light_sleeper ? "(Light sleeper)" : ""}</p>
            <p>${escapeHtml(formatEnum(d.work_mode))} (${escapeHtml(formatHour(d.work_start_hour))} – ${escapeHtml(formatHour(d.work_end_hour))})</p>
          </div>
          <div class="review-card">
            <h4>Cleanliness, Food &amp; Habits</h4>
            <p>Cleanliness ${escapeHtml(d.cleanliness_level)}/5 · ${escapeHtml(formatEnum(d.cleaning_habit))}</p>
            <p>Diet: ${escapeHtml(formatEnum(d.diet))}${d.strict_veg_kitchen ? " (Strict veg kitchen)" : ""}</p>
            <p>Smoking: ${escapeHtml(formatEnum(d.smoking))} · Drinking: ${escapeHtml(formatEnum(d.drinking))}</p>
          </div>
          <div class="review-card">
            <h4>Social &amp; Pets</h4>
            <p>${escapeHtml(formatEnum(d.social_style))} · Guests: ${escapeHtml(formatEnum(d.guests_frequency))} · Noise: ${escapeHtml(d.noise_level)}/5</p>
            <p>Pets: ${escapeHtml(formatEnum(d.pets))} · ${d.shares_groceries ? "Open to shared groceries" : "Separate groceries"}</p>
            ${d.bio ? `<p class="review-bio">“${escapeHtml(d.bio)}”</p>` : ""}
          </div>
        </div>
      `;
    }

    this.container.innerHTML = `
      <div class="card wizard-card">
        <div class="wizard-header">
          <div>
            <h2>Tell us how you live</h2>
            <p class="muted">Step ${this.step + 1} of ${STEPS.length} · ${STEPS[this.step].label}</p>
          </div>
          <span class="privacy-pill" title="Privacy guarantee">🔒 Your answers are only used to calculate matches.</span>
        </div>

        <div class="wizard-steps" role="tablist" aria-label="Questionnaire steps">${stepsNav}</div>
        <div class="progress-track" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}">
          <div class="progress-fill" style="width: ${pct}%"></div>
        </div>

        <form id="wizard-form" novalidate>
          ${bodyHtml}
          <div class="wizard-actions">
            <button type="button" class="btn btn-secondary" id="wizard-prev" ${this.step === 0 ? "disabled" : ""}>Back</button>
            ${
              this.step < STEPS.length - 1
                ? `<button type="button" class="btn btn-primary" id="wizard-next">Next: ${STEPS[this.step + 1].label} →</button>`
                : `<button type="submit" class="btn btn-primary" id="wizard-submit" ${this.submitting ? "disabled" : ""}>
                    ${this.submitting ? "Finding matches..." : "Save & Find My Matches ✨"}
                  </button>`
            }
          </div>
        </form>
      </div>
    `;

    this.bindEvents();
  }

  bindEvents() {
    const root = this.container;

    root.querySelectorAll("[data-toggle-field]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-toggle-field");
        this.draft[key] = !this.draft[key];
        btn.classList.toggle("is-on", this.draft[key]);
        btn.setAttribute("aria-checked", this.draft[key] ? "true" : "false");
      });
    });

    const cleanSlider = root.querySelector("#cleanliness_level");
    if (cleanSlider) {
      cleanSlider.addEventListener("input", () => {
        const val = Number(cleanSlider.value);
        this.draft.cleanliness_level = val;
        const badge = root.querySelector("#cleanliness_level_badge");
        if (badge) badge.textContent = CLEAN_LABELS[val - 1];
      });
    }

    const noiseSlider = root.querySelector("#noise_level");
    if (noiseSlider) {
      noiseSlider.addEventListener("input", () => {
        const val = Number(noiseSlider.value);
        this.draft.noise_level = val;
        const badge = root.querySelector("#noise_level_badge");
        if (badge) badge.textContent = NOISE_LABELS[val - 1];
      });
    }

    const bioInput = root.querySelector("#bio");
    if (bioInput) {
      bioInput.addEventListener("input", () => {
        const counter = root.querySelector("#bio-counter");
        if (counter) counter.textContent = `${bioInput.value.length} / 300`;
      });
    }

    root.querySelectorAll("[data-jump-step]").forEach((pill) => {
      pill.addEventListener("click", () => {
        const target = Number(pill.getAttribute("data-jump-step"));
        this.readCurrentStepInputs();
        if (target > this.step) {
          for (let s = this.step; s < target; s++) {
            const errs = validateStep(s, this.draft);
            if (Object.keys(errs).length) {
              this.errors = errs;
              this.step = s;
              this.render();
              return;
            }
          }
        }
        this.errors = {};
        this.step = target;
        this.render();
      });
    });

    root.querySelector("#wizard-prev")?.addEventListener("click", () => {
      this.readCurrentStepInputs();
      this.errors = {};
      this.step = Math.max(0, this.step - 1);
      this.render();
    });

    root.querySelector("#wizard-next")?.addEventListener("click", () => {
      this.readCurrentStepInputs();
      const errs = validateStep(this.step, this.draft);
      if (Object.keys(errs).length) {
        this.errors = errs;
        this.render();
        return;
      }
      this.errors = {};
      this.step = Math.min(STEPS.length - 1, this.step + 1);
      this.render();
    });

    root.querySelector("#wizard-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (this.submitting) return;
      this.submitting = true;
      this.render();
      try {
        await this.onSubmit({ ...this.draft });
      } finally {
        this.submitting = false;
      }
    });
  }
}
