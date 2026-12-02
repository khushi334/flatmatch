/**
 * API client with automatic offline Mock Mode when API_BASE_URL is blank.
 */

import { findTopMatches, scorePair, summarizeCityDealbreakers } from "./matching.js";
import { DEMO_PROFILES } from "./mockData.js";

function getConfig() {
  return window.FLATMATCH_CONFIG || { API_BASE_URL: "", AUTH_ENABLED: false };
}

export function isMockMode() {
  return !String(getConfig().API_BASE_URL || "").trim();
}

// In-memory mock store (no localStorage dependence)
const mockStore = {
  profiles: new Map(DEMO_PROFILES.map((p) => [p.user_id, { ...p }]))
};

export function resetMockStore() {
  mockStore.profiles = new Map(DEMO_PROFILES.map((p) => [p.user_id, { ...p }]));
}

export function loadMockSamples() {
  for (const p of DEMO_PROFILES) {
    mockStore.profiles.set(p.user_id, { ...p });
  }
  return mockStore.profiles.size;
}

export function listMockProfiles() {
  return Array.from(mockStore.profiles.values());
}

async function apiFetch(path, options = {}, authToken = null) {
  const base = String(getConfig().API_BASE_URL || "").replace(/\/+$/, "");
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {})
  };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  const resp = await fetch(`${base}${path}`, { ...options, headers });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const details = Array.isArray(data.details) ? ` (${data.details.join(" ")})` : "";
    throw new Error((data.error || `Request failed with status ${resp.status}`) + details);
  }
  return data;
}

export async function saveProfile(profile, authToken = null) {
  if (isMockMode()) {
    const userId = profile.user_id || `user-${Date.now().toString(36)}`;
    const saved = { ...profile, user_id: userId };
    mockStore.profiles.set(userId, saved);
    return { profile: saved };
  }
  return apiFetch("/profiles", { method: "POST", body: JSON.stringify(profile) }, authToken);
}

export async function fetchProfile(userId, authToken = null) {
  if (isMockMode()) {
    const prof = mockStore.profiles.get(userId);
    if (!prof) throw new Error("Profile not found in mock store.");
    return { profile: { ...prof } };
  }
  return apiFetch(`/profiles/${encodeURIComponent(userId)}`, {}, authToken);
}

export async function fetchMatches(userId, limit = 5, authToken = null) {
  if (isMockMode()) {
    const target = mockStore.profiles.get(userId);
    if (!target) throw new Error("Create your profile or pick a demo persona first.");
    const candidates = Array.from(mockStore.profiles.values());
    const matches = findTopMatches(target, candidates, limit);
    const excluded_summary = summarizeCityDealbreakers(target, candidates);
    return { user_id: userId, count: matches.length, matches, excluded_summary };
  }
  return apiFetch(`/matches/${encodeURIComponent(userId)}?limit=${encodeURIComponent(limit)}`, {}, authToken);
}

export async function fetchComparison(idA, idB, authToken = null) {
  if (isMockMode()) {
    const profA = mockStore.profiles.get(idA);
    const profB = mockStore.profiles.get(idB);
    if (!profA || !profB) throw new Error("Both profiles must exist to compare.");
    return {
      user_a: { ...profA },
      user_b: { ...profB },
      comparison: scorePair(profA, profB)
    };
  }
  return apiFetch(
    `/compare?a=${encodeURIComponent(idA)}&b=${encodeURIComponent(idB)}`,
    {},
    authToken
  );
}

export async function seedDemoProfiles(authToken = null) {
  if (isMockMode()) {
    const count = loadMockSamples();
    return { message: `Loaded ${count} sample users in Mock Mode.`, count };
  }
  return apiFetch("/seed", { method: "POST", body: "{}" }, authToken);
}
