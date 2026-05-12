# VDIAgent Implementation Plan: Phase 5.1 - Proactive Alerting

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a webhook endpoint to receive external alerts and proactively push them to admins via IM platforms.

**Architecture:** Extend `BaseIMAdapter` with `send_alert_card`. Create an `AlertPayload` model. Implement `POST /alerts` in FastAPI to route alerts to all registered IM adapters.

**Tech Stack:** Python 3.10+, FastAPI, Pydantic, HTTPX.

---

### Task 1: Extend IM Adapters with Alert Cards

**Files:**
- Modify: `src/vdiagent/adapters/base.py`
- Modify: `src/vdiagent/adapters/wecom.py`
- Modify: `src/vdiagent/adapters/dingtalk.py`
- Modify: `src/vdiagent/adapters/lark.py`

- [ ] **Step 1: Update `BaseIMAdapter` interface**

```python
# In src/vdiagent/adapters/base.py
    @abstractmethod
    async def send_alert_card(self, user_id: str, level: str, title: str, content: str, target_id: str) -> Dict[str, Any]:
        """Send a proactive alert card."""
        pass
```

- [ ] **Step 2: Implement in `WeComAdapter`**

```python
# In src/vdiagent/adapters/wecom.py
    async def send_alert_card(self, user_id: str, level: str, title: str, content: str, target_id: str) -> Dict[str, Any]:
        token = await self._get_access_token()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}"
        color = "warning" if level.lower() == "warning" else "critical"
        markdown = f"## 🚨 VDI Alert ({level})\n\n**{title}**\n\n{content}\n\n**Target:** {target_id}"
        payload = {
            "touser": user_id,
            "msgtype": "markdown",
            "agentid": self.agent_id,
            "markdown": {"content": markdown}
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload)
            return resp.json()
```

- [ ] **Step 3: Implement in `DingTalkAdapter`**

```python
# In src/vdiagent/adapters/dingtalk.py
    async def send_alert_card(self, user_id: str, level: str, title: str, content: str, target_id: str) -> Dict[str, Any]:
        token = await self._get_access_token()
        url = f"https://api.dingtalk.com/v1.0/robot/oToMessages/batchSend"
        headers = {"x-acs-dingtalk-access-token": token}
        markdown = f"### 🚨 VDI Alert ({level})\n\n**{title}**\n\n{content}\n\n**Target:** {target_id}"
        msg_param = {
            "title": f"Alert: {title}",
            "text": markdown,
            "btns": [{"title": "Check Status", "actionURL": f"https://vdi.example.com/vms/{target_id}"}]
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

- [ ] **Step 4: Implement in `LarkAdapter`**

```python
# In src/vdiagent/adapters/lark.py
    async def send_alert_card(self, user_id: str, level: str, title: str, content: str, target_id: str) -> Dict[str, Any]:
        token = await self._get_tenant_access_token()
        url = f"https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"
        headers = {"Authorization": f"Bearer {token}"}
        template = "orange" if level.lower() == "warning" else "red"
        card = {
            "header": {"title": {"tag": "plain_text", "content": f"🚨 {title}"}, "template": template},
            "elements": [
                {"tag": "div", "text": {"tag": "lark_md", "content": f"**Level:** {level}\n**Target:** {target_id}\n\n{content}"}},
                {"tag": "action", "actions": [{"tag": "button", "text": {"tag": "plain_text", "content": "Analyze"}, "type": "primary"}]}
            ]
        }
        payload = {"receive_id": user_id, "msg_type": "interactive", "card": json.dumps(card)}
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers)
            return resp.json()
```

- [ ] **Step 5: Commit**

```bash
git add src/vdiagent/adapters/
git commit -m "feat: add send_alert_card to all IM adapters"
```

---

### Task 2: Alert Ingestion Endpoint

**Files:**
- Modify: `src/vdiagent/server.py`
- Modify: `src/vdiagent/models.py`

- [ ] **Step 1: Create Alert Model**

```python
# In src/vdiagent/models.py
class AlertPayload(BaseModel):
    level: str  # "warning" or "critical"
    title: str
    description: str
    target_id: str
    admin_ids: Optional[list[str]] = None # Optional specific admins to notify
```

- [ ] **Step 2: Implement `/alerts` endpoint**

```python
# In src/vdiagent/server.py
from vdiagent.models import AlertPayload

@app.post("/alerts")
async def receive_alert(alert: AlertPayload):
    # For now, notify all users configured in env or a hardcoded admin
    # In a real app, look up admins in a DB
    target_admin = os.getenv("ADMIN_IM_USER_ID", "default_admin")
    
    results = []
    # Push to all registered platforms
    for platform in ["wecom", "dingtalk", "lark"]:
        adapter = registry.get(platform)
        if adapter:
            try:
                res = await adapter.send_alert_card(
                    user_id=target_admin,
                    level=alert.level,
                    title=alert.title,
                    content=alert.description,
                    target_id=alert.target_id
                )
                results.append({platform: "sent", "resp": res})
            except Exception as e:
                results.append({platform: "failed", "error": str(e)})
                
    return {"status": "processed", "results": results}
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/server.py src/vdiagent/models.py
git commit -m "feat: add /alerts endpoint and ingestion logic"
```

---

### Task 3: Verification Test for Proactive Alerts

**Files:**
- Create: `tests/test_proactive_alerts.py`

- [ ] **Step 1: Write test for alert routing**

```python
import pytest
from fastapi.testclient import TestClient
from vdiagent.server import app
from unittest.mock import patch, AsyncMock

client = TestClient(app)

@pytest.mark.asyncio
async def test_alert_endpoint_routing():
    alert_data = {
        "level": "critical",
        "title": "Host Offline",
        "description": "KVM-01 is unreachable",
        "target_id": "host-kvm-01"
    }
    
    # Mock the adapter send_alert_card
    with patch("vdiagent.adapters.wecom.WeComAdapter.send_alert_card", new_callable=AsyncMock) as mock_send:
        mock_send.return_value = {"errcode": 0}
        response = client.post("/alerts", json=alert_data)
        assert response.status_code == 200
        assert response.json()["status"] == "processed"
```

- [ ] **Step 2: Commit**

```bash
git add tests/test_proactive_alerts.py
git commit -m "test: add verification for proactive alerts"
```
