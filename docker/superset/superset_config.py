# Superset Configuration for KokOps
# This file is mounted into the container at /app/pythonpath/superset_config.py

import os

# Flask secret key
SECRET_KEY = os.environ.get(
    "SUPERSET_SECRET_KEY", "kokops_superset_secret_key_change_me"
)

# Guest token secret for embedded dashboards
GUEST_TOKEN_JWT_SECRET = os.environ.get(
    "GUEST_TOKEN_JWT_SECRET", "kokops_guest_token_secret_change_me"
)
GUEST_TOKEN_JWT_ALGO = "HS256"
GUEST_TOKEN_HEADER_NAME = "X-GuestToken"
GUEST_TOKEN_JWT_EXP_SECONDS = 300

# SQLAlchemy connection string for Superset metadata database
# Using SQLite for simplicity in local development
SQLALCHEMY_DATABASE_URI = "sqlite:////app/superset_home/superset.db"

# Enable embedding features
FEATURE_FLAGS = {
    "EMBEDDABLE_CHARTS": True,
    "EMBEDDED_SUPERSET": True,
    "ENABLE_TEMPLATE_PROCESSING": True,
}

# CORS configuration for iframe embedding
ENABLE_CORS = True
CORS_OPTIONS = {
    "supports_credentials": True,
    "allow_headers": ["*"],
    "resources": ["/*"],
    "origins": ["*"],
}

# Allow iframes from any origin
HTTP_HEADERS = {
    "X-Frame-Options": "ALLOWALL",
}

# Disable Talisman (Content Security Policy) to allow iframe embedding
# Talisman enforces strict CSP which blocks cross-origin iframe embedding
TALISMAN_ENABLED = False

# Disable CSP warning
CONTENT_SECURITY_POLICY_WARNING = False

# Session cookie settings for cross-origin requests
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = False
SESSION_COOKIE_HTTPONLY = True

# Public role for embedded dashboards
PUBLIC_ROLE_LIKE = "Gamma"

# Disable CSRF for embedded charts (not recommended for production)
WTF_CSRF_ENABLED = False

# Row limit for queries
ROW_LIMIT = 10000

# Default cache timeout
CACHE_DEFAULT_TIMEOUT = 60

# Enable OAuth for future use
# ENABLE_PROXY_FIX = True
