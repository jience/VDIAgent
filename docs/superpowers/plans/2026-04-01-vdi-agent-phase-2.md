# VDIAgent Implementation Plan: Phase 2 - Event-Driven Logic

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement state persistence and a webhook callback mechanism for the VDIAgent to handle asynchronous VDI operations.

**Architecture:** Use `langgraph`'s persistence layer with a Postgres checkpointer and a FastAPI server to listen for webhooks that trigger graph resumption.

**Tech Stack:** Python 3.10+, FastAPI, LangGraph, psycopg (PostgreSQL), Pytest.

---

### Task 1: Webhook Listener Setup (FastAPI)

**Files:**
- Create: `src/vdiagent/server.py`
- Test: `tests/test_server.py`

- [ ] **Step 1: Write failing test for webhook endpoint**

```python
from fastapi.testclient import TestClient
from vdiagent.server import app

client = TestClient(app)

def test_webhook_received():
    response = client.post("/webhook", json={"task_id": "123", "status": "success"})
    assert response.status_code == 200
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_server.py`
Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Implement FastAPI server skeleton**

```python
from fastapi import FastAPI, BackgroundTasks
from pydantic import BaseModel

app = FastAPI()

class WebhookPayload(BaseModel):
    task_id: str
    status: str

@app.post("/webhook")
async def handle_webhook(payload: WebhookPayload):
    # Logic to resume LangGraph goes here in Task 3
    return {"message": "Webhook received"}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_server.py`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/vdiagent/server.py tests/test_server.py
git commit -m "feat: setup FastAPI webhook listener"
```

---

### Task 2: PostgreSQL Persistence Layer

**Files:**
- Create: `src/vdiagent/persistence.py`
- Modify: `requirements.txt`
- Modify: `src/vdiagent/agent.py`

- [ ] **Step 1: Update dependencies**

```text
# requirements.txt
... (existing)
fastapi
uvicorn
psycopg[binary]
langgraph-checkpoint-postgres
```

- [ ] **Step 2: Initialize dependencies in virtual environment**

Run: `pip install fastapi uvicorn "psycopg[binary]" langgraph-checkpoint-postgres`

- [ ] **Step 3: Create Postgres Checkpointer utility**

```python
import os
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import Connection

def get_checkpointer():
    # In a real app, use a connection pool. For now, simple connection.
    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    conn = Connection.connect(conn_info)
    return PostgresSaver(conn)
```

- [ ] **Step 4: Update Agent to use checkpointer**

```python
# In src/vdiagent/agent.py
from vdiagent.persistence import get_checkpointer

def create_vdi_graph():
    # ... existing graph definition ...
    checkpointer = get_checkpointer()
    return workflow.compile(checkpointer=checkpointer)
```

- [ ] **Step 5: Commit**

```bash
git add src/vdiagent/persistence.py src/vdiagent/agent.py requirements.txt
git commit -m "feat: add PostgreSQL state persistence"
```

---

### Task 3: Interrupt & Callback Logic (Event-Driven)

**Files:**
- Modify: `src/vdiagent/agent.py`
- Modify: `src/vdiagent/server.py`

- [ ] **Step 1: Add interrupt/wait node to LangGraph**

```python
# In src/vdiagent/agent.py
from langgraph.constants import START, END

def create_vdi_graph():
    # ... 
    workflow.add_node("wait_for_platform", lambda x: x) # Passive node
    
    # Conditional edge: if task is async, go to wait_for_platform
    def route_after_provision(state):
        if state.get("task_id"):
            return "wait_for_platform"
        return END

    workflow.add_conditional_edges("agent", route_after_provision)
    workflow.add_edge("wait_for_platform", END)
    
    return workflow.compile(checkpointer=checkpointer, interrupt_before=["wait_for_platform"])
```

- [ ] **Step 2: Implement graph resumption in Webhook Listener**

```python
# In src/vdiagent/server.py
from vdiagent.agent import create_vdi_graph

graph = create_vdi_graph()

@app.post("/webhook")
async def handle_webhook(payload: WebhookPayload):
    # Retrieve the state by thread_id (task_id mapping needed in real app)
    # This example assumes task_id is used as thread_id for simplicity
    thread_id = payload.task_id 
    config = {"configurable": {"thread_id": thread_id}}
    
    # Update the graph with completion info and resume
    graph.update_state(config, {"messages": [f"Platform update: {payload.status}"]})
    return {"message": "Graph resumed"}
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/agent.py src/vdiagent/server.py
git commit -m "feat: implement graph interrupt and webhook callback resumption"
```

---

### Task 4: Integration Test for Async Provisioning

**Files:**
- Create: `tests/test_integration_async.py`

- [ ] **Step 1: Write integration test**

```python
import pytest
from vdiagent.agent import create_vdi_graph
from vdiagent.server import app
from fastapi.testclient import TestClient

@pytest.mark.asyncio
async def test_async_provisioning_flow():
    graph = create_vdi_graph()
    thread_id = "test-thread-456"
    config = {"configurable": {"thread_id": thread_id}}
    
    # 1. Start provisioning
    inputs = {"messages": ["Create 10 desktops"]}
    # This will pause before 'wait_for_platform'
    for event in graph.stream(inputs, config):
        pass
    
    state = graph.get_state(config)
    assert state.next[0] == "wait_for_platform"
    
    # 2. Simulate Webhook
    client = TestClient(app)
    client.post("/webhook", json={"task_id": thread_id, "status": "completed"})
    
    # 3. Check resumed state
    state = graph.get_state(config)
    # Verify the message from webhook is present
    assert any("completed" in m for m in state.values["messages"])
```

- [ ] **Step 2: Run all tests**

Run: `pytest`
Expected: All tests pass.

- [ ] **Step 3: Commit**

```bash
git add tests/test_integration_async.py
git commit -m "test: add integration test for async webhook flow"
```
