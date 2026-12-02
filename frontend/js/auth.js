/**
 * Amazon Cognito Hosted UI (OAuth2 Authorization Code + PKCE) helper.
 * Active whenever window.FLATMATCH_CONFIG.AUTH_ENABLED === true.
 */

function base64UrlEncode(bytes) {
  return btoa(String.fromCharCode(...new Uint8Array(bytes)))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

async function createPkcePair() {
  const randomBytes = new Uint8Array(32);
  crypto.getRandomValues(randomBytes);
  const verifier = base64UrlEncode(randomBytes);
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  const challenge = base64UrlEncode(digest);
  return { verifier, challenge };
}

export function isAuthEnabled() {
  const cfg = window.FLATMATCH_CONFIG || {};
  return Boolean(cfg.AUTH_ENABLED && cfg.COGNITO_DOMAIN && cfg.COGNITO_CLIENT_ID);
}

export function parseJwtClaims(token) {
  try {
    return JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
  } catch {
    return null;
  }
}

export function parseJwtSub(token) {
  return parseJwtClaims(token)?.sub || null;
}

export function parseJwtEmail(token) {
  return parseJwtClaims(token)?.email || null;
}

export async function handleAuthRedirectIfPresent() {
  if (!isAuthEnabled()) return null;
  const params = new URLSearchParams(window.location.search);
  const code = params.get("code");
  if (!code) {
    return sessionStorage.getItem("flatmatch_id_token");
  }

  const cfg = window.FLATMATCH_CONFIG;
  const verifier = sessionStorage.getItem("flatmatch_pkce_verifier") || "";
  const body = new URLSearchParams({
    grant_type: "authorization_code",
    client_id: cfg.COGNITO_CLIENT_ID,
    code,
    redirect_uri: cfg.REDIRECT_URI,
    code_verifier: verifier
  });

  const resp = await fetch(`${cfg.COGNITO_DOMAIN}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: body.toString()
  });

  if (!resp.ok) {
    throw new Error("Cognito sign-in token exchange failed.");
  }

  const tokens = await resp.json();
  const token = tokens.id_token || tokens.access_token || "";
  if (token) {
    sessionStorage.setItem("flatmatch_id_token", token);
  }
  sessionStorage.removeItem("flatmatch_pkce_verifier");
  window.history.replaceState({}, "", window.location.pathname + window.location.hash);
  return token;
}

async function openHostedUi(endpoint) {
  const cfg = window.FLATMATCH_CONFIG;
  const { verifier, challenge } = await createPkcePair();
  sessionStorage.setItem("flatmatch_pkce_verifier", verifier);
  const url =
    `${cfg.COGNITO_DOMAIN}/${endpoint}?response_type=code` +
    `&client_id=${encodeURIComponent(cfg.COGNITO_CLIENT_ID)}` +
    `&redirect_uri=${encodeURIComponent(cfg.REDIRECT_URI)}` +
    `&scope=${encodeURIComponent("email openid profile")}` +
    `&code_challenge_method=S256&code_challenge=${encodeURIComponent(challenge)}`;
  window.location.assign(url);
}

export function startCognitoLogin() {
  return openHostedUi("login");
}

export function startCognitoSignup() {
  return openHostedUi("signup");
}

export function logoutCognito() {
  sessionStorage.removeItem("flatmatch_id_token");
  const cfg = window.FLATMATCH_CONFIG;
  const url =
    `${cfg.COGNITO_DOMAIN}/logout?client_id=${encodeURIComponent(cfg.COGNITO_CLIENT_ID)}` +
    `&logout_uri=${encodeURIComponent(cfg.REDIRECT_URI)}`;
  window.location.assign(url);
}
