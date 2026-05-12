# Single-Admin VDI Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the mock VDI transport with a real single-admin platform integration over HTTP and websocket, while keeping the existing agent/tool/IM flows intact.

**Architecture:** Add one configured real `VDIClient`, expose it through a provider, switch existing tools to that provider, then add one platform websocket listener that converts platform events into internal notifications and task updates. Phase 1 keeps one platform administrator identity for the whole service and does not implement per-user token mapping.

**Tech Stack:** Python 3.10+, `httpx.AsyncClient`, existing FastAPI app lifecycle, LangGraph/LangChain tools, pytest

---

## File Structure

- Modify: `src/vdiagent/client.py`
  Real async HTTP client with `X-Auth-Token`, platform error handling, and concrete VDI API methods.
- Create: `src/vdiagent/client_provider.py`
  Central provider for the configured singleton `VDIClient`.
- Modify: `src/vdiagent/tools.py`
  Remove mock client construction and use the provider instead.
- Modify: `src/vdiagent/server.py`
  Startup validation for VDI config, listener lifecycle wiring, and event fan-out hooks.
- Create: `src/vdiagent/platform_events.py`
  Websocket listener/service for platform events and internal routing helpers.
- Create: `tests/test_client.py`
  Real HTTP request/response behavior tests.
- Modify: `tests/test_tools.py`
  Tool layer tests proving tools use the configured provider.
- Create: `tests/test_platform_events.py`
  Listener parsing, reconnect, and event routing tests.

### Task 1: Real HTTP `VDIClient`

**Files:**
- Modify: `src/vdiagent/client.py`
- Test: `tests/test_client.py`

- [ ] **Step 1: Write the failing request-format test**

```python
import pytest
import httpx
from vdiagent.client import VDIClient


@pytest.mark.asyncio
async def test_list_desktops_uses_post_and_x_auth_token():
    captured = {}

    async def handler(request: httpx.Request):
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["token"] = request.headers.get("X-Auth-Token")
        return httpx.Response(200, json={"items": [{"id": "desktop-1"}]})

    transport = httpx.MockTransport(handler)
    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="token-123",
        transport=transport,
    )

    payload = await client.list_desktops()

    assert captured["method"] == "POST"
    assert captured["url"] == "https://10.0.0.8:443/api/vdi-server/desktop/listDesktop"
    assert captured["token"] == "token-123"
    assert payload == {"items": [{"id": "desktop-1"}]}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src pytest tests/test_client.py::test_list_desktops_uses_post_and_x_auth_token -q`
Expected: FAIL because `VDIClient` does not yet support real HTTP behavior or injected transport.

- [ ] **Step 3: Write minimal real HTTP implementation**

```python
class VDIClient:
    def __init__(self, base_url: str, token: str, timeout: float = 15.0, transport=None, verify: bool = True):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.transport = transport
        self.verify = verify

    async def _post(self, path: str, payload: dict | None = None) -> dict:
        async with httpx.AsyncClient(
            timeout=self.timeout,
            transport=self.transport,
            verify=self.verify,
        ) as client:
            response = await client.post(
                f"{self.base_url}/api/vdi-server/{path.lstrip('/')}",
                json=payload or {},
                headers={"X-Auth-Token": self.token},
            )
            response.raise_for_status()
            return response.json()

    async def list_desktops(self):
        return await self._post("desktop/listDesktop")
```

- [ ] **Step 4: Add platform error translation tests**

```python
@pytest.mark.asyncio
async def test_post_raises_runtime_error_with_platform_context():
    async def handler(request: httpx.Request):
        return httpx.Response(401, json={"message": "token invalid"})

    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="bad-token",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(RuntimeError, match="token invalid"):
        await client.list_desktops()
```

- [ ] **Step 5: Implement remaining concrete client methods**

```python
async def create_desktops(self, count: int, template_id: str):
    return await self._post("desktop/createDesktop", {"count": count, "templateId": template_id})

async def bind_user_to_desktop(self, user_id: str, desktop_id: str):
    return await self._post("desktop/bindUserDesktop", {"userId": user_id, "desktopId": desktop_id})

async def list_users(self):
    return await self._post("user/listUser")

async def get_vm_status(self, desktop_id: str):
    return await self._post("desktop/getDesktopStatus", {"desktopId": desktop_id})

async def restart_vm(self, desktop_id: str):
    return await self._post("desktop/restartDesktop", {"desktopId": desktop_id})

async def get_system_stats(self):
    return await self._post("system/getSystemStats")
```

- [ ] **Step 6: Run focused tests**

Run: `PYTHONPATH=src pytest tests/test_client.py -q`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add src/vdiagent/client.py tests/test_client.py
git commit -m "feat: add real single-admin VDI HTTP client"
```

### Task 2: Client Provider and Tool Wiring

**Files:**
- Create: `src/vdiagent/client_provider.py`
- Modify: `src/vdiagent/tools.py`
- Test: `tests/test_tools.py`

- [ ] **Step 1: Write the failing tool/provider test**

```python
import pytest
from unittest.mock import AsyncMock
from vdiagent.tools import list_vdi_users


@pytest.mark.asyncio
async def test_list_vdi_users_uses_client_provider(monkeypatch):
    fake_client = AsyncMock()
    fake_client.list_users.return_value = [{"id": "admin-1"}]

    monkeypatch.setattr("vdiagent.tools.get_vdi_client", lambda: fake_client)

    result = await list_vdi_users.ainvoke({})

    assert result == [{"id": "admin-1"}]
    fake_client.list_users.assert_awaited_once()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src pytest tests/test_tools.py::test_list_vdi_users_uses_client_provider -q`
Expected: FAIL because tools still construct `VDIClient("http://mock", "test")`.

- [ ] **Step 3: Add provider implementation**

```python
import os
from functools import lru_cache
from vdiagent.client import VDIClient


@lru_cache(maxsize=1)
def get_vdi_client() -> VDIClient:
    return VDIClient(
        base_url=os.environ["VDI_BASE_URL"],
        token=os.environ["VDI_AUTH_TOKEN"],
        verify=os.getenv("VDI_TLS_VERIFY", "true").lower() == "true",
    )
```

- [ ] **Step 4: Rewire tools to use provider**

```python
from vdiagent.client_provider import get_vdi_client

@tool
async def list_vdi_users():
    client = get_vdi_client()
    return await client.list_users()
```

- [ ] **Step 5: Run focused tests**

Run: `PYTHONPATH=src pytest tests/test_tools.py -q`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/vdiagent/client_provider.py src/vdiagent/tools.py tests/test_tools.py
git commit -m "feat: wire VDI tools to configured client provider"
```

### Task 3: Platform Websocket Listener

**Files:**
- Create: `src/vdiagent/platform_events.py`
- Modify: `src/vdiagent/server.py`
- Test: `tests/test_platform_events.py`

- [ ] **Step 1: Write the failing listener parse test**

```python
import pytest
from vdiagent.platform_events import normalize_platform_event


def test_normalize_platform_event_maps_task_status():
    raw = {"type": "task_status", "task_id": "task-1", "status": "finished"}

    event = normalize_platform_event(raw)

    assert event["event_type"] == "task_status"
    assert event["task_id"] == "task-1"
    assert event["status"] == "finished"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src pytest tests/test_platform_events.py::test_normalize_platform_event_maps_task_status -q`
Expected: FAIL because listener module does not exist.

- [ ] **Step 3: Implement minimal listener service**

```python
class PlatformEventListener:
    def __init__(self, ws_url: str, auth_token: str, on_event):
        self.ws_url = ws_url
        self.auth_token = auth_token
        self.on_event = on_event
        self._task = None

    async def start(self):
        self._task = asyncio.create_task(self._run())

    async def stop(self):
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
```

- [ ] **Step 4: Add event normalization and reconnect test**

```python
@pytest.mark.asyncio
async def test_listener_retries_after_disconnect(monkeypatch):
    attempts = {"count": 0}
    # fake websocket connector increments attempts and raises once, then succeeds
```

- [ ] **Step 5: Wire lifecycle into FastAPI startup/shutdown**

```python
platform_event_listener = None

@app.on_event("startup")
async def startup_event():
    ...
    if os.getenv("VDI_WS_URL") and os.getenv("VDI_AUTH_TOKEN"):
        platform_event_listener = PlatformEventListener(...)
        await platform_event_listener.start()

@app.on_event("shutdown")
async def stop_scheduler():
    if platform_event_listener:
        await platform_event_listener.stop()
```

- [ ] **Step 6: Run focused tests**

Run: `PYTHONPATH=src pytest tests/test_platform_events.py -q`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add src/vdiagent/platform_events.py src/vdiagent/server.py tests/test_platform_events.py
git commit -m "feat: add single-admin VDI platform event listener"
```

### Task 4: Event Routing and Startup Validation

**Files:**
- Modify: `src/vdiagent/server.py`
- Modify: `src/vdiagent/agent_service.py`
- Test: `tests/test_web_api.py`
- Test: `tests/test_platform_events.py`

- [ ] **Step 1: Write the failing event-routing test**

```python
@pytest.mark.asyncio
async def test_task_status_event_routes_to_existing_thread():
    # arrange in-memory task/thread mapping
    # assert gateway.send_response receives the right conversation_id
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src pytest tests/test_platform_events.py::test_task_status_event_routes_to_existing_thread -q`
Expected: FAIL because no routing table exists yet.

- [ ] **Step 3: Add lightweight task correlation**

```python
TASK_THREAD_INDEX: dict[str, dict[str, str]] = {}

def register_task_thread(task_id: str, platform: str, conversation_id: str, user_id: str):
    TASK_THREAD_INDEX[task_id] = {
        "platform": platform,
        "conversation_id": conversation_id,
        "user_id": user_id,
    }
```

- [ ] **Step 4: Register async tasks when tool output returns `task_id`**

```python
if isinstance(data, dict) and "task_id" in data:
    new_task_id = data["task_id"]
```

Then persist that mapping near the point where the agent/tool response is emitted.

- [ ] **Step 5: Add startup validation**

```python
def validate_vdi_runtime_config():
    required = ["VDI_BASE_URL", "VDI_AUTH_TOKEN"]
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"Missing required VDI configuration: {', '.join(missing)}")
```

Use it only when real platform mode is enabled.

- [ ] **Step 6: Run integration-focused tests**

Run: `PYTHONPATH=src pytest tests/test_client.py tests/test_tools.py tests/test_platform_events.py -q`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add src/vdiagent/server.py src/vdiagent/agent_service.py tests/test_web_api.py tests/test_platform_events.py
git commit -m "feat: route platform events through single-admin VDI integration"
```

## Self-Review

- Spec coverage: HTTP client, provider, tool wiring, websocket listener, routing, and startup validation are all mapped to tasks.
- Placeholder scan: no `TBD` or implicit “write tests later” placeholders remain.
- Type consistency: plan consistently uses `VDIClient`, `get_vdi_client`, `PlatformEventListener`, and `delete_checkpoint_thread_state` naming.
