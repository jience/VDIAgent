# Repository Guidelines

## Project Structure & Module Organization
Core backend code lives in `src/vdiagent/`. Keep API and startup wiring in `server.py`, agent workflow logic in `agent.py` and `agent_service.py`, shared models in `models.py`, persistence code in `persistence.py`, and IM adapters under `src/vdiagent/channels/`. The embedded web client lives in `src/vdiagent/web/` with React source in `src/vdiagent/web/src/`. Tests are in `tests/` and generally mirror backend features with files such as `test_server.py` and `test_web_api.py`. Deployment and design notes live in `DEPLOY.md` and `docs/`.

## Build, Test, and Development Commands
Use Python 3.10+ for local backend work.

- `uv sync --dev`: install the project and development dependencies into the local `.venv`.
- `uv run pytest`: run the full Python test suite.
- `uv run pytest tests/test_web_api.py`: run a focused test module.
- `uv run uvicorn vdiagent.server:app --host 0.0.0.0 --port 8000`: run the backend locally.
- `cd src/vdiagent/web && npm install && npm run build`: build the Vite frontend into `src/vdiagent/web/dist`.
- `docker compose up -d`: start PostgreSQL and the API container locally.
- `./setup.sh`: create `.env`, validate required variables, run `uv sync --dev`, and optionally build containers.

## Coding Style & Naming Conventions
Follow existing style: 4-space indentation in Python, `snake_case` for modules/functions/tests, and `PascalCase` for classes and Pydantic models. In the React app, use `PascalCase` for components, `camelCase` for hooks and local variables, and keep files grouped by feature under `components/` and `hooks/`. Format Python with `black` and sort imports with `isort` before opening a PR.

## Testing Guidelines
Tests use `pytest` with `pytest-asyncio` for async flows. Name tests `test_*.py` and keep one responsibility per test function. Prefer focused unit tests around agent flow, API routes, persistence helpers, and channel adapters; add regression tests when changing callbacks, auth, or websocket behavior.

## Commit & Pull Request Guidelines
Recent history follows Conventional Commit prefixes such as `fix:`, `feat:`, `docs:`, `refactor:`, and `chore:`. Keep subjects imperative and scoped to one change. PRs should include a short summary, linked issue or task when applicable, test evidence (`uv run pytest ...`, `npm run build`), and screenshots for UI work under `src/vdiagent/web/`.

## Configuration & Security Tips
Do not commit real secrets. Start from `.env.example`, keep `LLM_API_KEY` and `JWT_SECRET` set locally, and verify platform-specific credentials before enabling WeCom, DingTalk, or Lark integrations.
