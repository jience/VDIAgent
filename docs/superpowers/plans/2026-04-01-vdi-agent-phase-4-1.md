# VDIAgent Implementation Plan: Phase 4.1 - Core IM Adapter Framework

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the abstract base classes and unified messaging models to support multi-platform IM integration (WeCom, DingTalk, Lark).

**Architecture:** An abstract `BaseIMAdapter` class defines the interface for all IM platforms. A `UnifiedMessage` model normalizes incoming requests. FastAPI routes are established for each platform.

**Tech Stack:** Python 3.10+, FastAPI, Pydantic, HTTPX.

---

### Task 1: Unified Messaging Models

**Files:**
- Create: `src/vdiagent/models.py`
- Create: `tests/test_models.py`

- [ ] **Step 1: Write failing test for models**

```python
from vdiagent.models import UnifiedMessage, PlatformType

def test_unified_message_validation():
    msg = UnifiedMessage(
        platform=PlatformType.WECOM,
        user_id="user123",
        text="Hello Agent",
        raw_payload={"foo": "bar"}
    )
    assert msg.user_id == "user123"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_models.py`
Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Implement models**

```python
from enum import Enum
from typing import Dict, Any, Optional
from pydantic import BaseModel

class PlatformType(str, Enum):
    WECOM = "wecom"
    DINGTALK = "dingtalk"
    LARK = "lark"

class UnifiedMessage(BaseModel):
    platform: PlatformType
    user_id: str
    text: Optional[str] = None
    raw_payload: Dict[str, Any]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_models.py`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/vdiagent/models.py tests/test_models.py
git commit -m "feat: add unified messaging models"
```

---

### Task 2: Base IM Adapter Abstract Class

**Files:**
- Create: `src/vdiagent/adapters/base.py`
- Create: `src/vdiagent/adapters/__init__.py`

- [ ] **Step 1: Implement Abstract Base Class**

```python
from abc import ABC, abstractmethod
from vdiagent.models import UnifiedMessage

class BaseIMAdapter(ABC):
    @abstractmethod
    async def parse_incoming(self, request_body: Any) -> UnifiedMessage:
        """Parse raw request from IM platform into UnifiedMessage."""
        pass

    @abstractmethod
    async def send_text(self, user_id: str, text: str):
        """Send a simple text message back to the user."""
        pass

    @abstractmethod
    async def send_task_card(self, user_id: str, title: str, content: str, task_id: str):
        """Send a rich task card."""
        pass
```

- [ ] **Step 2: Commit**

```bash
git add src/vdiagent/adapters/base.py src/vdiagent/adapters/__init__.py
git commit -m "feat: add BaseIMAdapter abstract class"
```

---

### Task 3: Platform Route Stubs in FastAPI

**Files:**
- Modify: `src/vdiagent/server.py`
- Create: `src/vdiagent/adapters/registry.py`

- [ ] **Step 1: Create Adapter Registry**

```python
# In src/vdiagent/adapters/registry.py
from typing import Dict
from vdiagent.adapters.base import BaseIMAdapter

class AdapterRegistry:
    _adapters: Dict[str, BaseIMAdapter] = {}

    @classmethod
    def register(cls, name: str, adapter: BaseIMAdapter):
        cls._adapters[name] = adapter

    @classmethod
    def get(cls, name: str) -> BaseIMAdapter:
        return cls._adapters.get(name)

registry = AdapterRegistry()
```

- [ ] **Step 2: Add IM Routes to Server**

```python
# In src/vdiagent/server.py
from fastapi import Request, HTTPException
from vdiagent.adapters.registry import registry

@app.post("/chat/{platform}")
async def handle_im_chat(platform: str, request: Request):
    adapter = registry.get(platform)
    if not adapter:
        raise HTTPException(status_code=404, detail="Platform adapter not implemented")
    
    body = await request.json() # Or xml for WeCom
    message = await adapter.parse_incoming(body)
    
    # Logic to call LangGraph with the message
    # For now, just return acknowledgment
    return {"status": "ok", "message": "Standard IM handler stub"}
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/adapters/registry.py src/vdiagent/server.py
git commit -m "feat: setup FastAPI routes and registry for IM adapters"
```

---

### Task 4: Agent State Update for IM Context

**Files:**
- Modify: `src/vdiagent/agent.py`

- [ ] **Step 1: Add platform context to AgentState**

```python
# In src/vdiagent/agent.py
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    task_id: str
    platform: str # "wecom", "dingtalk", etc.
    user_id: str
```

- [ ] **Step 2: Commit**

```bash
git add src/vdiagent/agent.py
git commit -m "feat: add IM context fields to AgentState"
```
