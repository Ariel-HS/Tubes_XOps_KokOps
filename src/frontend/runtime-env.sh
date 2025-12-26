#!/bin/sh
# Runtime environment injection script
# Generates env-config.js with environment variables at container startup
# This is necessary because Vite embeds VITE_* variables at build-time,
# but we need runtime configuration in Kubernetes

ENV_FILE="/usr/share/nginx/html/env-config.js"

# Default values if not set
VITE_API_BASE_URL=${VITE_API_BASE_URL:-"http://localhost:8004"}
VITE_SUPERSET_URL=${VITE_SUPERSET_URL:-"http://localhost:8088"}
VITE_SUPERSET_DASHBOARD_ID=${VITE_SUPERSET_DASHBOARD_ID:-""}
VITE_SUPERSET_CHART_ID=${VITE_SUPERSET_CHART_ID:-""}
VITE_ENABLE_MOCK_DATA=${VITE_ENABLE_MOCK_DATA:-"false"}

# Generate the config file
cat <<EOF > "$ENV_FILE"
// Runtime environment configuration
// Generated at container startup by runtime-env.sh
window.ENV = {
  VITE_API_BASE_URL: "${VITE_API_BASE_URL}",
  VITE_SUPERSET_URL: "${VITE_SUPERSET_URL}",
  VITE_SUPERSET_DASHBOARD_ID: "${VITE_SUPERSET_DASHBOARD_ID}",
  VITE_SUPERSET_CHART_ID: "${VITE_SUPERSET_CHART_ID}",
  VITE_ENABLE_MOCK_DATA: "${VITE_ENABLE_MOCK_DATA}"
};
EOF

echo "Generated runtime environment config at $ENV_FILE"
cat "$ENV_FILE"
