# VDIAgent (VDI Intelligent Agent) 🤖🛠️

VDIAgent is an intelligent assistant designed to manage Virtual Desktop Infrastructure (VDI) platforms through Instant Messaging (IM) platforms like **WeCom**, **DingTalk**, and **Lark / Feishu**.

## ✨ Key Features

-   **Multi-Platform Access**: Seamlessly interact with the agent through your favorite IM platform.
-   **Intelligent VDI Management**: Provision, restart, and manage virtual desktops using natural language commands.
-   **Smart System Inspection**: Generate detailed health reports for hosts and storage pools in Markdown format.
-   **Proactive Alerting**: Receive real-time alerts from your VDI system directly on your mobile device.
-   **Human-in-the-Loop Approvals**: Sensitive operations require administrator approval via interactive IM cards.
-   **Modern Web UI**: A React-based chat widget and control panel for multi-session support and streaming chat.
-   **LangGraph Powered**: Built on LangGraph for stateful multi-step agentic workflows.

---

## 🏗️ Architecture

-   **Backend**: Python 3.10+, FastAPI.
-   **Agent**: LangGraph, LangChain, OpenAI.
-   **Persistence**: PostgreSQL (via LangGraph Checkpointer).
-   **Adapters**: Extensible IM adapter layer (WeCom, DingTalk, Lark).

---

## ⚡ Quick Start

```bash
# Clone the project
git clone https://github.com/your-org/VDIAgent.git
cd VDIAgent

# Sync the Python environment
uv sync --dev

# Run the automated setup script
./setup.sh

# Edit .env and add your credentials
# (LLM_API_KEY, JWT_SECRET, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, etc.)

# Start the services
docker compose up -d
```

For more detailed information, see **[DEPLOY.md](DEPLOY.md)**.

## Environment Notes

- In `.env`, Docker Compose mode uses `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`.
- In `docker-compose.yml`, the `vdi-agent` container assembles its runtime `POSTGRES_URL` from those three variables.
- For local process mode, export `POSTGRES_URL` directly and run commands with `uv run`.
- Commit `uv.lock` whenever Python dependencies change so Docker and local installs stay in sync.
- Logging is controlled with `LOG_LEVEL` and `LOG_FILE`. By default logs go to console and `logs/vdiagent.log`.
- In Docker Compose mode, `./logs` is mounted to `/app/logs` so the log file survives container recreation.

---

## 🤖 Example Commands

-   "Provision 5 Windows 10 desktops for the finance team."
-   "Restart VM-01."
-   "Generate a system health report."
-   "Check the status of the primary storage pool."

---

## 📄 License

This project is licensed under the MIT License.
