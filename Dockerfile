
FROM python:3.12-slim AS runtime

# Prevent Python from writing .pyc files and enable unbuffered stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# ── Install uv (fast Python package manager) ─────────────────────────
RUN pip install --no-cache-dir uv

# ── Install dependencies first (layer caching) ───────────────────────
COPY requirements.txt .
RUN uv pip install --system --no-cache -r requirements.txt

# ── Copy project source ──────────────────────────────────────────────
COPY . .

# ── Expose the OpenEnv service port ──────────────────────────────────
EXPOSE 7860


CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "7860"]
