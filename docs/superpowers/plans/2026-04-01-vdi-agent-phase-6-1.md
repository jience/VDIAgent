# VDIAgent Implementation Plan: Phase 6.1 - Docker & Docker Compose Setup

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Provide a containerized environment for VDIAgent using Docker and Docker Compose.

**Architecture:** 
- `Dockerfile`: Multi-stage build for the FastAPI application.
- `docker-compose.yml`: Orchestrates the `vdi-agent` service and a `vdi-db` (Postgres) service.
- `.env.example`: A template for environment variables.

**Tech Stack:** Docker, Docker Compose, PostgreSQL 15+.

---

### Task 1: Dockerfile Implementation

**Files:**
- Create: `Dockerfile`
- Create: `.dockerignore`

- [ ] **Step 1: Create `.dockerignore`**

```text
.git
.venv
__pycache__
*.pyc
tests
.pytest_cache
docs
.idea
.superpowers
```

- [ ] **Step 2: Create `Dockerfile`**

```dockerfile
# Build stage
FROM python:3.10-slim AS builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

# Final stage
FROM python:3.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /root/.local /root/.local
COPY src/ /app/src/

ENV PATH=/root/.local/bin:$PATH
ENV PYTHONPATH=/app/src

EXPOSE 8000

CMD ["uvicorn", "vdiagent.server:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 3: Commit**

```bash
git add Dockerfile .dockerignore
git commit -m "feat: add Dockerfile and .dockerignore"
```

---

### Task 2: Docker Compose Configuration

**Files:**
- Create: `docker-compose.yml`
- Create: `.env.example`

- [ ] **Step 1: Create `docker-compose.yml`**

```yaml
services:
  vdi-db:
    image: postgres:15-alpine
    container_name: vdi-db
    restart: always
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-vdiuser}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-vdipass}
      POSTGRES_DB: ${POSTGRES_DB:-vdiagent}
    ports:
      - "5432:5432"
    volumes:
      - vdi_db_data:/var/lib/postgresql/data

  vdi-agent:
    build: .
    container_name: vdi-agent
    restart: always
    depends_on:
      - vdi-db
    environment:
      POSTGRES_URL: postgresql://${POSTGRES_USER:-vdiuser}:${POSTGRES_PASSWORD:-vdipass}@vdi-db:5432/${POSTGRES_DB:-vdiagent}
      OPENAI_API_KEY: ${OPENAI_API_KEY}
      WECOM_CORPID: ${WECOM_CORPID}
      WECOM_AGENT_ID: ${WECOM_AGENT_ID}
      WECOM_SECRET: ${WECOM_SECRET}
      WECOM_TOKEN: ${WECOM_TOKEN}
      WECOM_AES_KEY: ${WECOM_AES_KEY}
      DINGTALK_APP_KEY: ${DINGTALK_APP_KEY}
      DINGTALK_APP_SECRET: ${DINGTALK_APP_SECRET}
      DINGTALK_ROBOT_CODE: ${DINGTALK_ROBOT_CODE}
      LARK_APP_ID: ${LARK_APP_ID}
      LARK_APP_SECRET: ${LARK_APP_SECRET}
      LARK_VERIFICATION_TOKEN: ${LARK_VERIFICATION_TOKEN}
      LARK_ENCRYPT_KEY: ${LARK_ENCRYPT_KEY}
      ADMIN_IM_USER_ID: ${ADMIN_IM_USER_ID}
    ports:
      - "8000:8000"

volumes:
  vdi_db_data:
```

- [ ] **Step 2: Create `.env.example`**

```text
# Database Configuration
POSTGRES_USER=vdiuser
POSTGRES_PASSWORD=vdipass
POSTGRES_DB=vdiagent

# OpenAI Configuration
OPENAI_API_KEY=your_openai_api_key

# WeCom Configuration
WECOM_CORPID=your_corpid
WECOM_AGENT_ID=your_agent_id
WECOM_SECRET=your_secret
WECOM_TOKEN=your_token
WECOM_AES_KEY=your_aes_key

# DingTalk Configuration
DINGTALK_APP_KEY=your_app_key
DINGTALK_APP_SECRET=your_app_secret
DINGTALK_ROBOT_CODE=your_robot_code

# Lark Configuration
LARK_APP_ID=your_app_id
LARK_APP_SECRET=your_app_secret
LARK_VERIFICATION_TOKEN=your_verification_token
LARK_ENCRYPT_KEY=your_encrypt_key

# Global Admin Configuration
ADMIN_IM_USER_ID=your_admin_id
```

- [ ] **Step 3: Commit**

```bash
git add docker-compose.yml .env.example
git commit -m "feat: add docker-compose.yml and .env.example"
```

---

### Task 3: Verification

- [ ] **Step 1: Build Docker Image locally**

```bash
docker build -t vdiagent:latest .
```

- [ ] **Step 2: Validate Docker Compose structure**

```bash
docker compose config
```
