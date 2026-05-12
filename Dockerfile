# Stage 1: Frontend Build
FROM node:18-alpine AS frontend-builder
WORKDIR /web
COPY src/vdiagent/web/package.json ./
RUN npm install
COPY src/vdiagent/web/ ./
# Assume using vite/webpack to build, output to dist
RUN npm run build

# Stage 2: Backend Build
FROM python:3.10-slim AS backend-builder
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:0.10.11 /uv /uvx /bin/
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*
ENV UV_LINK_MODE=copy
ENV UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock* README.md ./
COPY src/ /app/src/
# Install dependencies and the project in non-editable mode for production
RUN uv sync --no-dev --frozen --no-editable

# Stage 3: Final Image
FROM python:3.10-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy results from previous stages
COPY --from=ghcr.io/astral-sh/uv:0.10.11 /uv /uvx /bin/
COPY --from=backend-builder /app/.venv /app/.venv
COPY --from=frontend-builder /web/dist /app/src/vdiagent/web/dist
COPY src/ /app/src/
COPY pyproject.toml uv.lock* README.md /app/

# Set environment variables to use the pre-installed virtual environment
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH=/app/src
ENV JWT_SECRET=change-me-in-production
ENV UV_PROJECT_ENVIRONMENT=/app/.venv

EXPOSE 8000
# Run uvicorn directly to bypass uv's runtime sync checks
CMD ["uvicorn", "vdiagent.server:app", "--host", "0.0.0.0", "--port", "8000"]
