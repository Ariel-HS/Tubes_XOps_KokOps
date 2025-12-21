# Superset Configuration for KokOps
# This file is mounted into the container at /app/pythonpath/superset_config.py

import os

# Flask secret key
SECRET_KEY = os.environ.get(
    "SUPERSET_SECRET_KEY", "kokops_superset_secret_key_change_me"
)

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
