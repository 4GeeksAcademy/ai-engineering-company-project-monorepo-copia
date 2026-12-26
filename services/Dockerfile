# =============================================================================
# Dockerfile — services/api (HealthCore Supplier Directory API)
# =============================================================================
# Build: docker build -t healthcore-api -f services/Dockerfile services/
# Run:   docker run -p 8000:8000 --env-file .env healthcore-api
# =============================================================================

FROM python:3.12-slim

WORKDIR /app

# --------------------------------------------------------------------------
# Runtime dependencies
# --------------------------------------------------------------------------
# requirements.txt includes `-e .` (editable self‑install), so pyproject.toml
# must be present at install time.
COPY api/requirements.txt api/pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

# --------------------------------------------------------------------------
# Application code
# --------------------------------------------------------------------------
COPY api/ .

# --------------------------------------------------------------------------
# Run
# --------------------------------------------------------------------------
EXPOSE 8000

# Note: in production the CMD below should be used.  For development
# docker-compose.yml overrides the command to enable hot‑reload.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]