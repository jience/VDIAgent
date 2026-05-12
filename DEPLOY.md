# VDIAgent Deployment & Configuration Guide

This guide provides step-by-step instructions for deploying the VDIAgent using Docker and configuring the supported IM platforms (WeCom, DingTalk, Lark).

## 📋 Prerequisites

- **Docker & Docker Compose**: Installed on your server.
- **VDI Platform API Access**: URL and token for your VDI management system.
- **OpenAI API Key**: For the AI agent's logic.
- **IM Platform Administrator Access**: To create and configure bots.

---

## 🚀 Quick Start

1.  **Clone the Repository**:
    ```bash
    git clone https://github.com/your-org/VDIAgent.git
    cd VDIAgent
    ```

2.  **Run the Setup Script**:
    ```bash
    chmod +x setup.sh
    ./setup.sh
    ```
    This will create a `.env` file from the template.

    Or sync dependencies directly with:
    ```bash
    uv sync --dev
    ```

3.  **Configure Environment Variables**:
    Edit the `.env` file and fill in the required credentials.
    For Docker Compose mode, configure `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`.
    The app still reads `POSTGRES_URL` internally, but Docker Compose assembles it for the container automatically.
    To persist logs, configure `LOG_LEVEL`, `LOG_FILE`, `LOG_MAX_BYTES`, and `LOG_BACKUP_COUNT`.

4.  **Start the Services**:
    ```bash
    docker compose up -d
    ```

5.  **Run Locally Without Docker (Optional)**:
    ```bash
    export POSTGRES_URL=postgresql://vdiuser:vdipass@localhost:5432/vdiagent
    uv run uvicorn vdiagent.server:app --host 0.0.0.0 --port 8000
    ```

---

## 🛠️ IM Platform Configuration

### 1. WeCom (企业微信)
-   **Create an Internal App**: In the [Admin Console](https://work.weixin.qq.com/wework_admin/login), go to `Apps -> Create App`.
-   **Get Credentials**: Note the `AgentId` and `Secret`.
-   **API Token & AES Key**: In `API Settings`, generate a `Token` and `EncodingAESKey`.
-   **Callback URL**: Set your server URL, e.g., `https://your-server.com/chat/wecom`.

### 2. DingTalk (钉钉)
-   **Create a Robot**: In the [DingTalk Open Platform](https://open-dev.dingtalk.com/), go to `Application Management -> Robots`.
-   **Get Credentials**: Note the `AppKey`, `AppSecret`, and `RobotCode`.
-   **Security Settings**: Enable `Outgoing Webhook` and set the URL to `https://your-server.com/chat/dingtalk`.

### 3. Lark / Feishu (飞书)
-   **Create a Custom App**: In the [Lark Developer Console](https://open.feishu.cn/), create a new internal app.
-   **Add Bot Capability**: Enable the `Bot` feature.
-   **Get Credentials**: Note the `App ID` and `App Secret`.
-   **Connection Mode**: Configure long connection support for the app and point any required bot/event subscription settings to `https://your-server.com/chat/lark`.

---

## 🚨 Alerts and Approvals

### Proactive Alerts
To push an alert to the agent, send a POST request to `/alerts`:
```bash
curl -X POST http://localhost:8000/alerts \
     -H "Content-Type: application/json" \
     -d '{
       "level": "critical",
       "title": "Storage Full",
       "description": "Storage pool A is at 95% capacity.",
       "target_id": "pool-a"
     }'
```

### Approval Flow
Sensitive operations (like deleting or rebooting VMs) will trigger an interactive card on the administrator's IM platform. Click **Approve** or **Reject** to resume or cancel the task.

---

## 🌐 Web UI Integration

VDIAgent provides a modern React-based Web UI that can be accessed directly or embedded into other portals.

### 1. Configuration
Ensure the following variables are set in your `.env` file:
-   `JWT_SECRET`: A long, random string used for authenticating web users.
-   `CORS_ORIGINS`: (Optional) Comma-separated list of allowed domains (e.g., `http://localhost:3000,https://myportal.com`).
-   `POSTGRES_USER`: PostgreSQL username for the Docker Compose database container.
-   `POSTGRES_PASSWORD`: PostgreSQL password for the Docker Compose database container.
-   `POSTGRES_DB`: PostgreSQL database name for the Docker Compose database container.
    If you run the app directly outside Docker Compose, export `POSTGRES_URL` yourself instead.

### 2. Accessing the Web UI
By default, the Web UI is served at `/web`:
```
http://your-server.com:8000/web
```

### 3. JWT Authentication
The Web UI requires a JWT token for security. In a production environment, your parent application should issue this token:
-   **Payload**: `{"user_id": "unique-user-id"}`
-   **Algorithm**: `HS256` using your `JWT_SECRET`.

---

## 🔍 Troubleshooting

-   **Check Logs**:
    ```bash
    docker compose logs -f vdi-agent
    ```
-   **Application Log File**: By default the app also writes rotating logs to `logs/vdiagent.log` inside the container or working directory.
    In Docker Compose mode, the host `./logs` directory is mounted to `/app/logs` for persistence.
-   **Database Issues**: Ensure the `vdi-db` container is running and healthy, and confirm `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` are set consistently in `.env`. The agent automatically creates the required tables on first start.
-   **Signature Verification Failures**: Double-check the `Token` and `Secret` in your `.env` file.
