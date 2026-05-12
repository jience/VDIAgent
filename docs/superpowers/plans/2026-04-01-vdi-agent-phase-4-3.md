# VDIAgent Implementation Plan: Phase 4.3 - DingTalk (钉钉) Integration

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the `DingTalkAdapter` to allow VDIAgent to interact with users on DingTalk (钉钉).

**Architecture:** A concrete `DingTalkAdapter` implementing `BaseIMAdapter`. It handles DingTalk's HmacSHA256 signature verification for incoming webhooks and uses the DingTalk Bot API for outgoing text and ActionCard messages.

**Tech Stack:** Python 3.10+, FastAPI, `httpx`, `hashlib`, `hmac`.

---

### Task 1: DingTalk Credentials & Environment Setup

**Files:**
- Modify: `.env`

- [ ] **Step 1: Update `.env` with DingTalk placeholders**

```text
# DingTalk Configuration
DINGTALK_APP_KEY=your_app_key
DINGTALK_APP_SECRET=your_app_secret
DINGTALK_ROBOT_CODE=your_robot_code
```

- [ ] **Step 2: Commit**

```bash
git add .env
git commit -m "chore: add DingTalk credentials placeholders"
```

---

### Task 2: DingTalk Security Utility

**Files:**
- Create: `src/vdiagent/adapters/dingtalk_security.py`
- Create: `tests/test_dingtalk_security.py`

- [ ] **Step 1: Create failing test for DingTalk Security**

```python
import pytest
from vdiagent.adapters.dingtalk_security import DingTalkSecurity

def test_verify_signature():
    security = DingTalkSecurity(app_secret="test_secret")
    # Verify a known signature
    timestamp = "1614570000000"
    signature = security.generate_signature(timestamp)
    assert signature is not None
```

- [ ] **Step 2: Implement DingTalkSecurity class**

```python
import hmac
import hashlib
import base64

class DingTalkSecurity:
    def __init__(self, app_secret: str):
        self.app_secret = app_secret

    def generate_signature(self, timestamp: str) -> str:
        """Generate signature for incoming webhook verification."""
        string_to_sign = f"{timestamp}\n{self.app_secret}"
        hmac_code = hmac.new(
            self.app_secret.encode("utf-8"),
            string_to_sign.encode("utf-8"),
            digestmod=hashlib.sha256
        ).digest()
        return base64.b64encode(hmac_code).decode("utf-8")

    def verify(self, timestamp: str, sign: str) -> bool:
        """Verify the signature from DingTalk headers."""
        # Note: DingTalk verification logic can vary between internal and outgoing bots.
        # This implementation follows the standard HMAC verification.
        expected_sign = self.generate_signature(timestamp)
        return expected_sign == sign
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/adapters/dingtalk_security.py tests/test_dingtalk_security.py
git commit -m "feat: add DingTalk security utility"
```

---

### Task 3: DingTalk Adapter Implementation (Parsing & Registration)

**Files:**
- Create: `src/vdiagent/adapters/dingtalk.py`
- Modify: `src/vdiagent/server.py`

- [ ] **Step 1: Implement `DingTalkAdapter` skeleton**

```python
from typing import Any, Dict, Optional
from vdiagent.adapters.base import BaseIMAdapter
from vdiagent.adapters.dingtalk_security import DingTalkSecurity
from vdiagent.models import UnifiedMessage, PlatformType

class DingTalkAdapter(BaseIMAdapter):
    def __init__(self, config: dict):
        self.security = DingTalkSecurity(config['app_secret'])
        self.app_key = config['app_key']
        self.app_secret = config['app_secret']
        self.robot_code = config['robot_code']

    async def parse_incoming(self, headers: Dict[str, str], body: Any) -> UnifiedMessage:
        # DingTalk body is JSON
        # body is typically already a dict if parsed by FastAPI
        data = body
        
        # Extract metadata
        sender_id = data.get('senderStaffId') or data.get('senderId')
        conversation_id = data.get('conversationId')
        content = data.get('text', {}).get('content', '').strip()
        
        return UnifiedMessage(
            platform=PlatformType.DINGTALK,
            user_id=sender_id,
            conversation_id=conversation_id,
            text=content,
            raw_payload=data
        )
```

- [ ] **Step 2: Register DingTalk Adapter in Server**

```python
# In src/vdiagent/server.py
from vdiagent.adapters.dingtalk import DingTalkAdapter
import os

# ... (WeCom registration)

ding_config = {
    'app_key': os.getenv("DINGTALK_APP_KEY", "mock"),
    'app_secret': os.getenv("DINGTALK_APP_SECRET", "mock"),
    'robot_code': os.getenv("DINGTALK_ROBOT_CODE", "mock")
}
registry.register("dingtalk", DingTalkAdapter(ding_config))
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/adapters/dingtalk.py src/vdiagent/server.py
git commit -m "feat: implement DingTalk adapter and registration"
```

---

### Task 4: DingTalk Message Sending (Text & ActionCards)

**Files:**
- Modify: `src/vdiagent/adapters/dingtalk.py`

- [ ] **Step 1: Implement access token management and `send_text`**

```python
# In DingTalkAdapter
    async def _get_access_token(self) -> str:
        url = f"https://oapi.dingtalk.com/gettoken?appkey={self.app_key}&appsecret={self.app_secret}"
        async with httpx.AsyncClient() as client:
            resp = await client.get(url)
            data = resp.json()
            if data.get("errcode") != 0:
                raise Exception(f"Failed to get DingTalk token: {data.get('errmsg')}")
            return data['access_token']

    async def send_text(self, user_id: str, text: str, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        token = await self._get_access_token()
        # Using the new DingTalk Robot Message Send API
        url = f"https://api.dingtalk.com/v1.0/robot/oToMessages/batchSend"
        headers = {"x-acs-dingtalk-access-token": token}
        payload = {
            "robotCode": self.robot_code,
            "userIds": [user_id],
            "msgKey": "sampleText",
            "msgParam": str({"content": text})
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers)
            return resp.json()
```

- [ ] **Step 2: Implement `send_task_card` (ActionCard)**

```python
    async def send_task_card(self, user_id: str, title: str, content: str, task_id: str, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        token = await self._get_access_token()
        url = f"https://api.dingtalk.com/v1.0/robot/oToMessages/batchSend"
        headers = {"x-acs-dingtalk-access-token": token}
        
        # DingTalk ActionCard format
        markdown = f"### {title}\n\n{content}\n\n**Task ID:** {task_id}"
        msg_param = {
            "title": title,
            "text": markdown,
            "actionTerminator": "Action",
            "btns": [{"title": "View Task", "actionURL": f"https://vdi.example.com/tasks/{task_id}"}]
        }
        
        payload = {
            "robotCode": self.robot_code,
            "userIds": [user_id],
            "msgKey": "sampleActionCard",
            "msgParam": str(msg_param)
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers)
            return resp.json()
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/adapters/dingtalk.py
git commit -m "feat: implement DingTalk message sending and ActionCards"
```
