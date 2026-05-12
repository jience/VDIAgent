# VDIAgent Implementation Plan: Phase 4.4 - Lark / Feishu (飞书) Integration

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the `LarkAdapter` to allow VDIAgent to interact with users on Lark / Feishu (飞书).

**Architecture:** A concrete `LarkAdapter` implementing `BaseIMAdapter`. It handles Lark's signature verification for incoming webhooks, URL verification challenge, and uses the Lark Open Platform API for outgoing text and interactive card messages.

**Tech Stack:** Python 3.10+, FastAPI, `httpx`, `hashlib`, `hmac`.

---

### Task 1: Lark Credentials & Environment Setup

**Files:**
- Modify: `.env`

- [ ] **Step 1: Update `.env` with Lark placeholders**

```text
# Lark Configuration
LARK_APP_ID=your_app_id
LARK_APP_SECRET=your_app_secret
LARK_VERIFICATION_TOKEN=your_verification_token
LARK_ENCRYPT_KEY=your_encrypt_key
```

- [ ] **Step 2: Commit**

```bash
git add .env
git commit -m "chore: add Lark credentials placeholders"
```

---

### Task 3: Lark Adapter Implementation (Parsing & Registration)

**Files:**
- Create: `src/vdiagent/adapters/lark.py`
- Modify: `src/vdiagent/server.py`

- [ ] **Step 1: Implement `LarkAdapter` skeleton**

```python
from typing import Any, Dict, Optional
from vdiagent.adapters.base import BaseIMAdapter
from vdiagent.models import UnifiedMessage, PlatformType

class LarkAdapter(BaseIMAdapter):
    def __init__(self, config: dict):
        self.app_id = config['app_id']
        self.app_secret = config['app_secret']
        self.verification_token = config['verification_token']
        self.encrypt_key = config['encrypt_key']

    async def parse_incoming(self, headers: Dict[str, str], body: Any) -> UnifiedMessage:
        # Lark body is JSON
        data = body
        
        # Handle URL Verification Challenge
        if data.get("type") == "url_verification":
            return UnifiedMessage(
                platform=PlatformType.LARK,
                user_id="system",
                conversation_id="system",
                text=data.get("challenge"),
                raw_payload=data
            )

        # Handle Message Events
        event = data.get("event", {})
        message = event.get("message", {})
        sender = event.get("sender", {})
        
        content_str = message.get("content", "{}")
        import json
        try:
            content_json = json.loads(content_str)
            text = content_json.get("text", "")
        except:
            text = content_str

        return UnifiedMessage(
            platform=PlatformType.LARK,
            user_id=sender.get("sender_id", {}).get("open_id", "unknown"),
            conversation_id=message.get("chat_id", "default"),
            text=text,
            raw_payload=data
        )

    async def send_text(self, user_id: str, text: str, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        # To be implemented in Task 4
        pass

    async def send_task_card(self, user_id: str, title: str, content: str, task_id: str, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        # To be implemented in Task 4
        pass
```

- [ ] **Step 2: Register Lark Adapter in Server**

```python
# In src/vdiagent/server.py
from vdiagent.adapters.lark import LarkAdapter
import os

# ... (Previous registrations)

lark_config = {
    'app_id': os.getenv("LARK_APP_ID", "mock"),
    'app_secret': os.getenv("LARK_APP_SECRET", "mock"),
    'verification_token': os.getenv("LARK_VERIFICATION_TOKEN", "mock"),
    'encrypt_key': os.getenv("LARK_ENCRYPT_KEY", "mock")
}
registry.register("lark", LarkAdapter(lark_config))

# Special handling for Lark URL Verification
@app.post("/chat/lark")
async def handle_lark_chat(request: Request):
    adapter = registry.get("lark")
    headers = dict(request.headers)
    body = await request.json()
    
    if body.get("type") == "url_verification":
        return {"challenge": body.get("challenge")}
        
    message = await adapter.parse_incoming(headers, body)
    return {"status": "ok", "received": message.text}
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/adapters/lark.py src/vdiagent/server.py
git commit -m "feat: implement Lark adapter and registration"
```

---

### Task 4: Lark Message Sending (Text & Interactive Cards)

**Files:**
- Modify: `src/vdiagent/adapters/lark.py`

- [ ] **Step 1: Implement access token management and `send_text`**

```python
# In LarkAdapter
    async def _get_tenant_access_token(self) -> str:
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {"app_id": self.app_id, "app_secret": self.app_secret}
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload)
            return resp.json().get("tenant_access_token")

    async def send_text(self, user_id: str, text: str, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        token = await self._get_tenant_access_token()
        url = f"https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"
        headers = {"Authorization": f"Bearer {token}"}
        import json
        payload = {
            "receive_id": user_id,
            "msg_type": "text",
            "content": json.dumps({"text": text})
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers)
            return resp.json()
```

- [ ] **Step 2: Implement `send_task_card` (Interactive Card)**

```python
    async def send_task_card(self, user_id: str, title: str, content: str, task_id: str, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        token = await self._get_tenant_access_token()
        url = f"https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"
        headers = {"Authorization": f"Bearer {token}"}
        
        card = {
            "config": {"wide_screen_mode": True},
            "header": {"title": {"tag": "plain_text", "content": title}, "template": "blue"},
            "elements": [
                {"tag": "div", "text": {"tag": "lark_md", "content": f"{content}\n\n**Task ID:** {task_id}"}},
                {"tag": "action", "actions": [{"tag": "button", "text": {"tag": "plain_text", "content": "View Task"}, "type": "primary", "url": f"https://vdi.example.com/tasks/{task_id}"}]}
            ]
        }
        
        import json
        payload = {
            "receive_id": user_id,
            "msg_type": "interactive",
            "card": json.dumps(card)
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers)
            return resp.json()
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/adapters/lark.py
git commit -m "feat: implement Lark message sending and interactive cards"
```
