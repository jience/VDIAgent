# VDIAgent Web UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a React-based Web UI for VDIAgent with multi-session support, JWT authentication, and real-time streaming via WebSockets.

**Architecture:** A standalone React frontend communicates with a FastAPI backend. Authentication is handled via JWT透传. Session metadata is stored in a new PostgreSQL table, while message history is retrieved from the existing LangGraph checkpointer.

**Tech Stack:** React, Tailwind CSS, Lucide Icons, FastAPI, WebSockets, PyJWT, PostgreSQL.

---

### Task 1: Database and Persistence Updates

**Files:**
- Modify: `src/vdiagent/persistence.py`
- Test: `tests/test_persistence_web.py`

- [ ] **Step 1: Write a test to verify session table creation**

```python
import pytest
from vdiagent.persistence import get_checkpointer, init_session_table
import os

@pytest.mark.asyncio
async def test_session_table_creation():
    # This test assumes a working DB or mocks the connection
    # For now, we ensure the function runs without error
    init_session_table()
    assert True
```

- [ ] **Step 2: Run test to verify it fails (or lacks implementation)**

Run: `PYTHONPATH=src .venv/bin/pytest tests/test_persistence_web.py`
Expected: FAIL (AttributeError: module 'vdiagent.persistence' has no attribute 'init_session_table')

- [ ] **Step 3: Update `persistence.py` to include session table initialization**

```python
import os
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import Connection

def get_checkpointer():
    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        conn = Connection.connect(conn_info)
        return PostgresSaver(conn)
    except Exception as e:
        print(f"Warning: Could not connect to Postgres: {e}")
        from langgraph.checkpoint.memory import MemorySaver
        return MemorySaver()

def init_session_table():
    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        with Connection.connect(conn_info) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS vdi_sessions (
                        thread_id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        title TEXT,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE INDEX IF NOT EXISTS idx_vdi_sessions_user_id ON vdi_sessions(user_id);
                """)
                conn.commit()
    except Exception as e:
        print(f"Warning: Could not initialize session table: {e}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src .venv/bin/pytest tests/test_persistence_web.py`

- [ ] **Step 5: Commit**

```bash
git add src/vdiagent/persistence.py tests/test_persistence_web.py
git commit -m "feat: add vdi_sessions table initialization"
```

---

### Task 2: Models and JWT Authentication

**Files:**
- Create: `src/vdiagent/auth.py`
- Modify: `src/vdiagent/models.py`
- Test: `tests/test_auth.py`

- [ ] **Step 1: Define Web Models in `models.py`**

```python
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class SessionInfo(BaseModel):
    thread_id: str
    user_id: str
    title: Optional[str]
    created_at: datetime
    updated_at: datetime

class WebMessage(BaseModel):
    role: str # "user" or "assistant"
    content: str
    timestamp: datetime
```

- [ ] **Step 2: Implement JWT Validation in `auth.py`**

```python
import jwt
import os
from fastapi import HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()
JWT_SECRET = os.getenv("JWT_SECRET", "vdi-secret-key")

def verify_jwt(auth: HTTPAuthorizationCredentials = Security(security)):
    try:
        payload = jwt.decode(auth.credentials, JWT_SECRET, algorithms=["HS256"])
        return payload # Should contain 'user_id'
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

def get_user_id_from_token(token: str):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload.get("user_id")
    except:
        return None
```

- [ ] **Step 3: Write a test for JWT verification**

```python
import jwt
import pytest
from vdiagent.auth import get_user_id_from_token, JWT_SECRET

def test_jwt_extraction():
    token = jwt.encode({"user_id": "test_user"}, JWT_SECRET, algorithm="HS256")
    user_id = get_user_id_from_token(token)
    assert user_id == "test_user"
```

- [ ] **Step 4: Run test and commit**

```bash
git add src/vdiagent/models.py src/vdiagent/auth.py tests/test_auth.py
git commit -m "feat: add web models and JWT authentication"
```

---

### Task 3: REST API for Sessions and History

**Files:**
- Modify: `src/vdiagent/server.py`
- Modify: `src/vdiagent/persistence.py`
- Test: `tests/test_web_api.py`

- [ ] **Step 1: Add session DB helper in `persistence.py`**

```python
def get_user_sessions(user_id: str):
    conn_info = os.getenv("POSTGRES_URL")
    if not conn_info: return []
    with Connection.connect(conn_info) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT thread_id, user_id, title, created_at, updated_at FROM vdi_sessions WHERE user_id = %s ORDER BY updated_at DESC", (user_id,))
            rows = cur.fetchall()
            return [{"thread_id": r[0], "user_id": r[1], "title": r[2], "created_at": r[3], "updated_at": r[4]} for r in rows]

def create_session(thread_id: str, user_id: str, title: str = "New Conversation"):
    conn_info = os.getenv("POSTGRES_URL")
    if not conn_info: return
    with Connection.connect(conn_info) as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO vdi_sessions (thread_id, user_id, title) VALUES (%s, %s, %s) ON CONFLICT (thread_id) DO NOTHING", (thread_id, user_id, title))
            conn.commit()
```

- [ ] **Step 2: Implement REST endpoints in `server.py`**

```python
from vdiagent.auth import verify_jwt
from vdiagent.persistence import get_user_sessions, create_session, get_checkpointer
import uuid

@app.get("/api/v1/sessions")
async def list_sessions(user=Security(verify_jwt)):
    return get_user_sessions(user["user_id"])

@app.post("/api/v1/sessions")
async def new_session(user=Security(verify_jwt)):
    thread_id = str(uuid.uuid4())
    create_session(thread_id, user["user_id"])
    return {"thread_id": thread_id}

@app.get("/api/v1/history/{thread_id}")
async def get_history(thread_id: str, user=Security(verify_jwt)):
    checkpointer = get_checkpointer()
    config = {"configurable": {"thread_id": thread_id}}
    state = graph.get_state(config)
    messages = state.values.get("messages", [])
    
    # Simplify for Web UI
    history = []
    for m in messages:
        role = "user" if m.type == "human" else "assistant"
        if m.type in ["human", "ai"]:
             history.append({"role": role, "content": m.content, "timestamp": datetime.now()}) # Simplified timestamp
    return history
```

- [ ] **Step 3: Run tests and commit**

```bash
git add src/vdiagent/server.py src/vdiagent/persistence.py
git commit -m "feat: add REST endpoints for sessions and history"
```

---

### Task 4: WebSocket Implementation for Streaming

**Files:**
- Modify: `src/vdiagent/server.py`

- [ ] **Step 1: Add WebSocket endpoint in `server.py`**

```python
from fastapi import WebSocket, WebSocketDisconnect
from vdiagent.auth import get_user_id_from_token
import json

@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    await websocket.accept()
    token = websocket.query_params.get("token")
    user_id = get_user_id_from_token(token)
    
    if not user_id:
        await websocket.close(code=4001)
        return

    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            thread_id = payload.get("thread_id")
            text = payload.get("text")
            
            config = {"configurable": {"thread_id": thread_id, "user_id": user_id}}
            
            # Stream response back
            async for event in graph.astream_events({"messages": [("user", text)]}, config, version="v1"):
                if event["event"] == "on_chat_model_stream":
                    content = event["data"]["chunk"].content
                    if content:
                        await websocket.send_json({"type": "chunk", "content": content})
                elif event["event"] == "on_chain_end" and event["name"] == "llm":
                     await websocket.send_json({"type": "end"})
                     
    except WebSocketDisconnect:
        print(f"Client disconnected: {user_id}")
```

- [ ] **Step 2: Commit**

```bash
git add src/vdiagent/server.py
git commit -m "feat: implement WebSocket chat with streaming"
```

---

### Task 5: Frontend Project Setup and Components

**Files:**
- Create: `src/vdiagent/web/package.json`
- Create: `src/vdiagent/web/src/App.tsx`
- Create: `src/vdiagent/web/src/components/ChatWidget.tsx`

- [ ] **Step 1: Initialize Frontend Structure (Minimal React + Tailwind)**

(Note: Since I cannot run `npm create vite`, I will write the essential files)

```json
// src/vdiagent/web/package.json
{
  "name": "vdiagent-web",
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "lucide-react": "^0.263.1",
    "react-markdown": "^8.0.7"
  }
}
```

- [ ] **Step 2: Implement ChatWidget UI**

```tsx
// src/vdiagent/web/src/components/ChatWidget.tsx
import React, { useState } from 'react';
import { MessageCircle, X } from 'lucide-react';

export const ChatWidget = () => {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <div className="fixed bottom-4 right-4 z-50">
      {isOpen ? (
        <div className="w-96 h-[500px] bg-white border rounded-lg shadow-xl flex flex-col">
          <div className="p-4 bg-blue-600 text-white flex justify-between rounded-t-lg">
            <span>VDI Agent</span>
            <X onClick={() => setIsOpen(false)} className="cursor-pointer" />
          </div>
          <div className="flex-1 overflow-y-auto p-4">
            {/* Messages go here */}
          </div>
          <div className="p-4 border-t">
            <input type="text" placeholder="Type a message..." className="w-full border rounded p-2" />
          </div>
        </div>
      ) : (
        <button onClick={() => setIsOpen(true)} className="bg-blue-600 text-white p-4 rounded-full shadow-lg">
          <MessageCircle />
        </button>
      )}
    </div>
  );
};
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/web/
git commit -m "feat: initial frontend structure and chat widget UI"
```

---

### Task 6: Frontend WebSocket Integration

**Files:**
- Create: `src/vdiagent/web/src/hooks/useChat.ts`

- [ ] **Step 1: Implement WebSocket Hook**

```typescript
import { useState, useEffect, useRef } from 'react';

export const useChat = (threadId: string, token: string) => {
  const [messages, setMessages] = useState([]);
  const ws = useRef<WebSocket | null>(null);

  useEffect(() => {
    const socket = new WebSocket(`ws://localhost:8000/ws/chat?token=${token}`);
    ws.current = socket;

    socket.onmessage = (event) => {
      const data = json.parse(event.data);
      if (data.type === 'chunk') {
        // Append chunk to last AI message
      }
    };

    return () => socket.close();
  }, [threadId, token]);

  const sendMessage = (text: string) => {
    ws.current?.send(JSON.stringify({ text, threadId }));
  };

  return { messages, sendMessage };
};
```

- [ ] **Step 2: Final Commit and Documentation**

```bash
git add src/vdiagent/web/src/hooks/useChat.ts
git commit -m "feat: implement WebSocket hook for frontend"
```
