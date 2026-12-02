/**
 * Safe DOM/string helpers, formatters, and toast alerts.
 */

export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function formatHour(hour) {
  const h = ((Number(hour) % 24) + 24) % 24;
  const suffix = h >= 12 ? "PM" : "AM";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${h12}:00 ${suffix}`;
}

export function formatInr(amount) {
  const num = Number(amount);
  if (!Number.isFinite(num)) return "Hidden";
  return "₹" + num.toLocaleString("en-IN");
}

const LABELS = {
  immediate: "Immediate",
  within_1_month: "Within 1 month",
  "1_to_3_months": "1–3 months",
  flexible: "Flexible",
  any: "Any",
  same: "Same gender only",
  female: "Female",
  male: "Male",
  non_binary: "Non-binary",
  prefer_not_to_say: "Prefer not to say",
  daily: "Daily",
  few_times_a_week: "Few times a week",
  weekly: "Weekly",
  rarely: "Rarely",
  never: "Never",
  sometimes: "Sometimes",
  often: "Often",
  regularly: "Regularly",
  social: "Social",
  office: "Office",
  wfh: "Work from home",
  hybrid: "Hybrid",
  student: "Student",
  vegetarian: "Vegetarian",
  eggetarian: "Eggetarian",
  non_vegetarian: "Non-vegetarian",
  vegan: "Vegan",
  introvert: "Introvert",
  balanced: "Balanced",
  extrovert: "Extrovert",
  have: "Have pets",
  ok: "OK with pets",
  not_ok: "No pets"
};

export function formatEnum(val) {
  if (!val) return "—";
  return LABELS[val] || String(val).replace(/_/g, " ");
}

export function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.setAttribute("role", "status");
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.classList.add("toast-hide");
    setTimeout(() => toast.remove(), 250);
  }, 3800);
}
