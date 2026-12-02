// Copy to frontend/config.js to run locally in offline Mock Mode.
// When deploying to AWS, scripts/deploy_frontend.py or deploy_frontend.sh generates config.js automatically.
window.FLATMATCH_CONFIG = {
  API_BASE_URL: "",
  AUTH_ENABLED: false,
  COGNITO_DOMAIN: "",
  COGNITO_CLIENT_ID: "",
  REDIRECT_URI: window.location.origin + window.location.pathname
};
