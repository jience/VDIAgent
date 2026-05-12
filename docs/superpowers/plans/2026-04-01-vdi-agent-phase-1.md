# VDIAgent Implementation Plan: Phase 1 - Foundation & Core Tools

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the foundational LangGraph orchestrator and the core REST API tools for the VDIAgent.

**Architecture:** A stateful LangGraph orchestrator that uses a ReAct pattern to route user requests to specialized VDI tools. The tools interact with a mocked VDI Platform REST API.

**Tech Stack:** Python 3.10+, LangChain, LangGraph, HTTPX, Pytest.

---

### Task 1: Project Initialization & Environment Setup

**Files:**
- Create: `pyproject.toml`
- Create: `requirements.txt`
- Create: `.env`

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[project]
name = "vdiagent"
version = "0.1.0"
dependencies = [
    "langchain",
    "langgraph",
    "langchain-openai",
    "httpx",
    "pydantic",
    "python-dotenv"
]

[project.optional-dependencies]
dev = [
    "pytest",
    "pytest-asyncio",
    "black",
    "isort"
]
```

- [ ] **Step 2: Create `requirements.txt`**

```text
langchain
langgraph
langchain-openai
httpx
pydantic
python-dotenv
pytest
pytest-asyncio
```

- [ ] **Step 3: Create `.env` template**

```text
OPENAI_API_KEY=your_key_here
VDI_PLATFORM_URL=http://localhost:8000
VDI_API_TOKEN=mock_token
```

- [ ] **Step 4: Initialize virtual environment and install dependencies**

Run: `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
Expected: Installation completes without errors.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml requirements.txt .env
git commit -m "chore: initialize project and dependencies"
```

---

### Task 2: Core REST API Client (Mocked)

**Files:**
- Create: `src/vdiagent/client.py`
- Create: `tests/test_client.py`

- [ ] **Step 1: Write failing test for API client**

```python
import pytest
from vdiagent.client import VDIClient

@pytest.mark.asyncio
async def test_get_desktops():
    client = VDIClient(base_url="http://mock", token="test")
    desktops = await client.list_desktops()
    assert isinstance(desktops, list)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_client.py`
Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Implement VDIClient**

```python
import httpx

class VDIClient:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url
        self.token = token
        self.headers = {"Authorization": f"Bearer {token}"}

    async def list_desktops(self):
        # Mocking for now
        return [{"id": "vm-1", "name": "HR-Desktop-01", "status": "running"}]

    async def create_desktops(self, count: int, template_id: str):
        # Mocking return of task_id
        return {"task_id": "task-123", "status": "pending"}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_client.py`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/vdiagent/client.py tests/test_client.py
git commit -m "feat: add VDI REST API client"
```

---

### Task 3: LangGraph Skeleton & Routing

**Files:**
- Create: `src/vdiagent/agent.py`
- Create: `tests/test_agent.py`

- [ ] **Step 1: Write failing test for agent routing**

```python
from vdiagent.agent import create_vdi_graph

def test_graph_initialization():
    graph = create_vdi_graph()
    assert graph is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_agent.py`
Expected: FAIL

- [ ] **Step 3: Implement LangGraph skeleton**

```python
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI

class AgentState(TypedDict):
    messages: Annotated[list, "The messages in the conversation"]
    task_id: str

def create_vdi_graph():
    workflow = StateGraph(AgentState)
    
    # Define nodes (simplified for skeleton)
    def call_model(state):
        return {"messages": [state["messages"][-1]]} # Mock response

    workflow.add_node("agent", call_model)
    workflow.set_entry_point("agent")
    workflow.add_edge("agent", END)
    
    return workflow.compile()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_agent.py`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/vdiagent/agent.py tests/test_agent.py
git commit -m "feat: add LangGraph skeleton"
```

---

### Task 4: Provisioning Tool Implementation

**Files:**
- Create: `src/vdiagent/tools.py`
- Modify: `src/vdiagent/agent.py`

- [ ] **Step 1: Create Provisioning Tool**

```python
from langchain.tools import tool
from vdiagent.client import VDIClient

@tool
async def provision_desktops(count: int, template: str):
    """Provisions a batch of desktops based on a template."""
    client = VDIClient(base_url="http://mock", token="test")
    return await client.create_desktops(count, template)
```

- [ ] **Step 2: Register tool in Agent**

```python
# In src/vdiagent/agent.py
from vdiagent.tools import provision_desktops

def create_vdi_graph():
    # ... existing code ...
    tools = [provision_desktops]
    # Logic to bind tools to LLM goes here in Task 5
    return workflow.compile()
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/tools.py src/vdiagent/agent.py
git commit -m "feat: implement provisioning tool"
```
