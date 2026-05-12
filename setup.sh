#!/bin/bash

# VDIAgent Setup Script
# This script handles .env creation, dependency checks, and initial setup.

set -e

echo "🚀 Starting VDIAgent Setup..."

# 1. Check dependencies
if ! [ -x "$(command -v docker)" ]; then
  echo "❌ Error: docker is not installed." >&2
  exit 1
fi

if ! [ -x "$(command -v uv)" ]; then
  echo "❌ Error: uv is not installed." >&2
  exit 1
fi

# Check for 'docker compose' (modern) or 'docker-compose' (legacy)
if docker compose version >/dev/null 2>&1; then
  DOCKER_COMPOSE="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
  DOCKER_COMPOSE="docker-compose"
else
  echo "❌ Error: docker compose is not installed." >&2
  exit 1
fi

echo "✅ Found $DOCKER_COMPOSE"
echo "✅ Found uv"

# 2. Setup .env file
if [ ! -f .env ]; then
  echo "📝 Creating .env from .env.example..."
  cp .env.example .env
  echo "⚠️  Action Required: Edit .env and fill in your API keys and credentials."
else
  echo "✅ .env file already exists."
fi

# 3. Validate essential environment variables
echo "🔍 Validating .env file..."
ESSENTIAL_VARS=("LLM_API_KEY" "JWT_SECRET" "POSTGRES_USER" "POSTGRES_PASSWORD" "POSTGRES_DB")
MISSING_VARS=()

for var in "${ESSENTIAL_VARS[@]}"; do
  if grep -Eq "^${var}=(\\.\\.\\.|your[-_a-z0-9]+|your_secure_random_secret_here)?$" .env || ! grep -q "^$var=" .env; then
    MISSING_VARS+=("$var")
  fi
done

if [ ${#MISSING_VARS[@]} -ne 0 ]; then
  echo "⚠️  Warning: The following essential variables are not configured in .env: ${MISSING_VARS[*]}"
  echo "👉 Please edit .env before starting the services."
fi

# 4. Build containers
echo "📦 Sync Python environment with uv?"
read -p "Run uv sync --dev? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
  if [ -f uv.lock ]; then
    uv sync --dev --frozen
  else
    uv sync --dev
  fi
fi

# 5. Build containers
echo "🏗️  Build/Pull VDIAgent containers?"
read -p "Continue with build? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
  $DOCKER_COMPOSE build
fi

echo "✅ Setup complete!"
echo "👉 To start VDIAgent, run: $DOCKER_COMPOSE up -d"
