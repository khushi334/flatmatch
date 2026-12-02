/**
 * Main FlatMatch SPA controller: hash routing, theme toggle, demo drawer, and state.
 */

import {
  fetchComparison,
  fetchMatches,
  fetchProfile,
  isMockMode,
  listMockProfiles,
  resetMockStore,
  saveProfile,
  seedDemoProfiles
} from "./api.js";
import {
  handleAuthRedirectIfPresent,
  isAuthEnabled,
  logoutCognito,
  parseJwtEmail,
  parseJwtSub,
  startCognitoLogin,
  startCognitoSignup
} from "./auth.js";
import { renderCompare } from "./compare.js";
import { DEMO_PERSONAS } from "./mockData.js";
import { renderResults, renderResultsSkeleton } from "./results.js";
import { escapeHtml, showToast } from "./utils.js";
import { ProfileWizard } from "./wizard.js";

const state = {
  theme: "light",
  currentUser: null,
  matches: [],
  limit: 5,
  compareIds: [null, null],
  authToken: null,
  demoOpen: false
};

let wizard = null;

function setTheme(theme) {
  state.theme = theme;
  document.documentElement.setAttribute("data-theme", theme);
  const btn = document.getElementById("theme-toggle");
  if (btn) {
    btn.textContent = theme === "dark" ? "☀️ Light" : "🌙 Dark";
    btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
  }
}

function setDrawerOpen(open) {
  state.demoOpen = open;
  const drawer = document.getElementById("demo-drawer");
  const toggleBtn = document.getElementById("demo-toggle-btn");
  if (drawer) drawer.classList.toggle("is-open", open);
  if (drawer) drawer.setAttribute("aria-hidden", open ? "false" : "true");
  if (toggleBtn) toggleBtn.setAttribute("aria-expanded", open ? "true" : "false");
}

function renderDemoDrawer() {
  const list = document.getElementById("demo-personas-list");
  if (!list) return;
  list.innerHTML = DEMO_PERSONAS.map(
    (p, idx) => `
      <button type="button" class="persona-btn" data-persona-idx="${idx}">
        <strong>${escapeHtml(p.label)}</strong>
        <span>${escapeHtml(p.subtitle)}</span>
      </button>
    `
  ).join("");

  list.querySelectorAll("[data-persona-idx]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const persona = DEMO_PERSONAS[Number(btn.getAttribute("data-persona-idx"))];
      if (!persona) return;
      try {
        const saved = await saveProfile({ ...persona.profile }, state.authToken);
        state.currentUser = saved.profile;
        wizard?.setDraft(saved.profile);
        setDrawerOpen(false);
        showToast(`Active persona: ${saved.profile.display_name}`, "success");
        window.location.hash = "#results";
        await loadAndRenderMatches();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

async function loadAndRenderMatches() {
  const container = document.getElementById("view-results");
  if (!container) return;

  if (!state.currentUser) {
    renderResults(container, {
      currentUser: null,
      matches: [],
      limit: state.limit,
      onLimitChange: () => {},
      onCompare: () => {},
      onEditProfile: () => {}
    });
    return;
  }

  renderResultsSkeleton(container);
  try {
    const res = await fetchMatches(state.currentUser.user_id, state.limit, state.authToken);
    state.matches = res.matches || [];
    renderResults(container, {
      currentUser: state.currentUser,
      matches: state.matches,
      excludedSummary: res.excluded_summary || {},
      limit: state.limit,
      onLimitChange: async (newLimit) => {
        state.limit = newLimit;
        await loadAndRenderMatches();
      },
      onCompare: (idA, idB) => {
        state.compareIds = [idA, idB];
        window.location.hash = `#compare?a=${encodeURIComponent(idA)}&b=${encodeURIComponent(idB)}`;
      },
      onEditProfile: () => {
        if (state.currentUser) wizard?.setDraft(state.currentUser);
        window.location.hash = "#profile";
      }
    });
  } catch (err) {
    showToast(err.message, "error");
    renderResults(container, {
      currentUser: state.currentUser,
      matches: [],
      limit: state.limit,
      onLimitChange: () => {},
      onCompare: () => {},
      onEditProfile: () => {
        window.location.hash = "#profile";
      }
    });
  }
}

async function loadAndRenderCompare(idA, idB) {
  const container = document.getElementById("view-compare");
  if (!container) return;

  const known = new Map();
  if (state.currentUser) known.set(state.currentUser.user_id, state.currentUser);
  for (const m of state.matches) known.set(m.candidate.user_id, m.candidate);
  if (isMockMode()) {
    for (const p of listMockProfiles()) known.set(p.user_id, p);
  }
  const allProfiles = Array.from(known.values());

  const resolvedA = idA || state.currentUser?.user_id || allProfiles[0]?.user_id;
  const resolvedB = idB || state.matches[0]?.candidate?.user_id || allProfiles[1]?.user_id;

  if (!resolvedA || !resolvedB) {
    renderCompare(container, {
      userA: null,
      userB: null,
      comparison: null,
      allProfiles,
      onSelectPair: (a, b) => loadAndRenderCompare(a, b),
      onBack: () => {
        window.location.hash = "#results";
      }
    });
    return;
  }

  try {
    const res = await fetchComparison(resolvedA, resolvedB, state.authToken);
    renderCompare(container, {
      userA: res.user_a,
      userB: res.user_b,
      comparison: res.comparison,
      allProfiles,
      onSelectPair: (a, b) => {
        window.location.hash = `#compare?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`;
      },
      onBack: () => {
        window.location.hash = "#results";
      }
    });
  } catch (err) {
    showToast(err.message, "error");
  }
}

function handleRoute() {
  const rawHash = window.location.hash || "#landing";
  const [routePart, queryPart] = rawHash.split("?");
  const route = ["#landing", "#profile", "#results", "#compare"].includes(routePart) ? routePart : "#landing";

  document.querySelectorAll(".view-section").forEach((sec) => {
    sec.hidden = `#${sec.id.replace("view-", "")}` !== route;
  });

  document.querySelectorAll("[data-nav]").forEach((link) => {
    const active = link.getAttribute("href") === route;
    link.classList.toggle("is-active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });

  if (route === "#results") {
    loadAndRenderMatches();
  } else if (route === "#compare") {
    const params = new URLSearchParams(queryPart || "");
    loadAndRenderCompare(params.get("a"), params.get("b"));
  }
}

function renderAuthControls() {
  const box = document.getElementById("auth-controls");
  const banner = document.getElementById("auth-banner");
  const cloudAuthActive = isAuthEnabled() && !isMockMode();

  if (box) {
    if (!cloudAuthActive) {
      box.hidden = true;
      box.innerHTML = "";
    } else {
      box.hidden = false;
      if (state.authToken) {
        const email = parseJwtEmail(state.authToken) || "Signed in";
        box.innerHTML = `
          <span class="auth-user-pill" title="${escapeHtml(email)}">${escapeHtml(email)}</span>
          <button type="button" id="auth-logout-btn" class="btn btn-ghost btn-sm">Sign out</button>
        `;
        box.querySelector("#auth-logout-btn")?.addEventListener("click", logoutCognito);
      } else {
        box.innerHTML = `
          <button type="button" id="auth-signup-btn" class="btn btn-secondary btn-sm">Create account</button>
          <button type="button" id="auth-login-btn" class="btn btn-primary btn-sm">Sign in</button>
        `;
        box.querySelector("#auth-signup-btn")?.addEventListener("click", startCognitoSignup);
        box.querySelector("#auth-login-btn")?.addEventListener("click", startCognitoLogin);
      }
    }
  }

  if (banner) {
    if (!cloudAuthActive || state.authToken) {
      banner.hidden = true;
      banner.innerHTML = "";
    } else {
      banner.hidden = false;
      banner.innerHTML = `
        <div>
          <strong>Sign in or create an account to save your profile in AWS DynamoDB</strong>
          <p class="muted">Secured by Amazon Cognito. Your exact budget stays hidden from peers and bio is shared only with matches.</p>
        </div>
        <div class="auth-banner-actions">
          <button type="button" id="banner-signup-btn" class="btn btn-secondary">Create account</button>
          <button type="button" id="banner-login-btn" class="btn btn-primary">Sign in with Cognito</button>
        </div>
      `;
      banner.querySelector("#banner-signup-btn")?.addEventListener("click", startCognitoSignup);
      banner.querySelector("#banner-login-btn")?.addEventListener("click", startCognitoLogin);
    }
  }
}

async function init() {
  setTheme("light");
  const mockBadge = document.getElementById("mock-badge");
  if (mockBadge) {
    if (isMockMode()) {
      mockBadge.hidden = false;
      mockBadge.className = "badge badge-mock";
      mockBadge.textContent = "Mock mode";
    } else {
      mockBadge.hidden = false;
      mockBadge.className = "badge badge-cloud";
      mockBadge.textContent = "AWS Cloud";
    }
  }

  if (isAuthEnabled() && !isMockMode()) {
    try {
      const token = await handleAuthRedirectIfPresent();
      if (token) {
        state.authToken = token;
        const sub = parseJwtSub(token);
        if (sub) {
          try {
            const res = await fetchProfile(sub, token);
            state.currentUser = res.profile;
          } catch {
            // New user hasn't saved a profile yet
          }
        }
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }
  renderAuthControls();

  wizard = new ProfileWizard(document.getElementById("view-profile"), {
    onSubmit: async (draft) => {
      if (isAuthEnabled() && !isMockMode() && !state.authToken) {
        showToast("Please sign in or create an account first to save to AWS.", "error");
        return;
      }
      try {
        const res = await saveProfile(draft, state.authToken);
        state.currentUser = res.profile;
        showToast("Profile saved! Calculating compatibility...", "success");
        window.location.hash = "#results";
      } catch (err) {
        showToast(err.message, "error");
      }
    }
  });
  wizard.render();

  renderDemoDrawer();

  document.getElementById("theme-toggle")?.addEventListener("click", () => {
    setTheme(state.theme === "dark" ? "light" : "dark");
  });

  document.getElementById("demo-toggle-btn")?.addEventListener("click", () => {
    setDrawerOpen(!state.demoOpen);
  });

  document.getElementById("demo-close-btn")?.addEventListener("click", () => setDrawerOpen(false));

  document.getElementById("demo-load-samples")?.addEventListener("click", async () => {
    try {
      const res = await seedDemoProfiles(state.authToken);
      showToast(res.message || `Loaded ${res.count} sample users.`, "success");
      if (state.currentUser) await loadAndRenderMatches();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("demo-reset")?.addEventListener("click", () => {
    resetMockStore();
    state.currentUser = null;
    state.matches = [];
    wizard?.setDraft({});
    setDrawerOpen(false);
    showToast("Demo session reset.", "info");
    window.location.hash = "#landing";
  });

  document.addEventListener("click", (e) => {
    if (e.target.closest("[data-open-demo]")) {
      setDrawerOpen(true);
    }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && state.demoOpen) setDrawerOpen(false);
  });

  window.addEventListener("hashchange", handleRoute);
  handleRoute();
}

document.addEventListener("DOMContentLoaded", init);
