# Unified Decoupled IM Gateway Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Re-architect the IM and Web channels to separate Inbound (WebSocket) from Outbound (REST API) logic, make all IM platforms optional, and simplify configuration.

**Architecture:** 
- `BaseChannel` defines Inbound/Outbound contracts.
- Modular `PlatformClient` classes handle platform-specific REST API logic and Token management.
- `IMGateway` manages optional registration and routing.
- `server.py` handles conditional initialization based on environment variables.

**Tech Stack:** Python, FastAPI, httpx, lark-oapi, dingtalk-stream, wecom-aibot-sdk-python.

---

### Task 1: Update Base Architecture

**Files:**
- Modify: `src/vdiagent/channels/base.py`
- Modify: `src/vdiagent/gateway.py`

- [ ] **Step 1: Update `BaseChannel` contract**

```python
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Union, Callable
from vdiagent.models import UnifiedEvent, UnifiedResponse

class BaseChannel(ABC):
    @abstractmethod
    async def send(self, user_id: str, response: UnifiedResponse, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        """Orchestrates outgoing message conversion and transmission."""
        pass

    @abstractmethod
    async def start_listening(self, event_handler: Callable[[UnifiedEvent], Any]):
        """Starts the platform-specific long connection (WebSocket/Stream Mode)."""
        pass
```

- [ ] **Step 2: Update `IMGateway` for routing and optionality**

```python
import logging
from typing import Dict, Optional, Type, Union, Any
from vdiagent.channels.base import BaseChannel
from vdiagent.models import PlatformType, UnifiedResponse

logger = logging.getLogger("vdiagent.gateway")

class IMGateway:
    def __init__(self):
        self._channels: Dict[PlatformType, BaseChannel] = {}

    def register_channel(self, platform: PlatformType, channel: BaseChannel):
        self._channels[platform] = channel
        logger.info(f"Registered channel: {platform.value}")

    def get_channel(self, platform: Union[str, PlatformType]) -> BaseChannel:
        if isinstance(platform, str):
            platform = PlatformType(platform)
        channel = self._channels.get(platform)
        if not channel:
            raise ValueError(f"No channel registered for platform: {platform}")
        return channel

    async def send_response(self, user_id: str, platform: PlatformType, response: UnifiedResponse, conversation_id: Optional[str] = None):
        try:
            channel = self.get_channel(platform)
            await channel.send(user_id, response, conversation_id=conversation_id)
        except ValueError as e:
            logger.warning(f"Skipping response to {platform.value}: {e}")

gateway = IMGateway()
```

- [ ] **Step 3: Commit architecture base**

```bash
git add src/vdiagent/channels/base.py src/vdiagent/gateway.py
git commit -m "refactor: update base channel and gateway for decoupled architecture"
```

---

### Task 2: Modular Lark Client & Channel

**Files:**
- Modify: `src/vdiagent/channels/lark.py`
- Test: `tests/test_lark_channel.py`

- [ ] **Step 1: Create `LarkClient` class inside `lark.py`**

```python
import time
import httpx
import logging

class LarkClient:
    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self._token = None
        self._token_expires = 0

    async def get_token(self) -> str:
        if self._token and time.time() < self._token_expires:
            return self._token
        
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {"app_id": self.app_id, "app_secret": self.app_secret}
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.post(url, json=payload, timeout=10.0)
            resp.raise_for_status()
            data = resp.json()
            if data.get("code") != 0:
                raise Exception(f"Lark Token Error: {data.get('msg')}")
            self._token = data.get("tenant_access_token")
            self._token_expires = time.time() + data.get("expire", 7200) - 300
            return self._token

    async def post_message(self, payload: dict) -> dict:
        token = await self.get_token()
        url = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.post(url, json=payload, headers=headers, timeout=10.0)
            if resp.status_code != 200:
                logging.getLogger("vdiagent.lark_client").error(f"Lark API Error: {resp.status_code}, Body: {resp.text}")
            return resp.json()
```

- [ ] **Step 2: Update `LarkChannel` implementation**

```python
class LarkChannel(BaseChannel):
    def __init__(self, config: dict):
        self.app_id = config['app_id']
        self.app_secret = config['app_secret']
        self.client = LarkClient(self.app_id, self.app_secret)
        self.on_event_received = None
        
        # Dispatcher configuration (same as before but simplified)
        self.dispatcher = (
            EventDispatcherHandler.builder("", "")
            .register_p2_im_message_receive_v1(self._handle_message_v1)
            .register_p2_card_action_trigger(self._handle_card_action)
            .build()
        )

    async def send(self, user_id: str, response: UnifiedResponse, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        payload = self._format_payload(user_id, response)
        return await self.client.post_message(payload)

    def _format_payload(self, user_id: str, response: UnifiedResponse) -> dict:
        # Move previous payload formatting logic here
        # ... (rest of formatting logic)
        return payload

    async def start_listening(self, event_handler: Callable[[UnifiedEvent], Any]):
        # Implementation using Thread isolation from Task 3.3 previous work
        # ...
```

- [ ] **Step 3: Verify with `tests/test_lark_channel.py`**

Run: `pytest tests/test_lark_channel.py`
Expected: PASS

- [ ] **Step 4: Commit Lark refactor**

```bash
git add src/vdiagent/channels/lark.py
git commit -m "refactor: implement modular Lark client and decoupled channel"
```

---

### Task 3: Global Initialization & Optional Channels

**Files:**
- Modify: `src/vdiagent/server.py`
- Modify: `.env.example`

- [ ] **Step 1: Refactor `startup_event` in `server.py`**

```python
@app.on_event("startup")
async def startup_event():
    init_session_table()
    
    def dispatch_event(event):
        asyncio.run_coroutine_threadsafe(agent_service.process_event(event), asyncio.get_event_loop())

    # Web Channel (Always)
    web_channel = WebChannel()
    gateway.register_channel(PlatformType.WEB, web_channel)
    await web_channel.start_listening(dispatch_event)

    # Optional IM Channels
    im_configs = [
        (PlatformType.LARK, LarkChannel, ["LARK_APP_ID", "LARK_APP_SECRET"]),
        (PlatformType.DINGTALK, DingTalkChannel, ["DINGTALK_APP_KEY", "DINGTALK_APP_SECRET"]),
        (PlatformType.WECOM, WeComChannel, ["WECOM_BOT_ID", "WECOM_SECRET"]),
    ]

    for platform, channel_class, required_keys in im_configs:
        config = {k.lower().replace(f"{platform.value}_", ""): os.getenv(k) for k in required_keys}
        # Add optional keys too
        if platform == PlatformType.LARK:
            config["verification_token"] = os.getenv("LARK_VERIFICATION_TOKEN", "")
            config["encrypt_key"] = os.getenv("LARK_ENCRYPT_KEY", "")

        if all(config.values()):
            try:
                channel = channel_class(config)
                gateway.register_channel(platform, channel)
                await channel.start_listening(dispatch_event)
                logger.info(f"Initialized {platform.value} channel")
            except Exception as e:
                logger.error(f"Failed to initialize {platform.value}: {e}")
```

- [ ] **Step 2: Update `.env.example` to reflect optional status**

```env
# Lark (Feishu) - Optional
LARK_APP_ID=
LARK_APP_SECRET=
LARK_VERIFICATION_TOKEN= # Optional
LARK_ENCRYPT_KEY= # Optional
```

- [ ] **Step 3: Final Verification**

Run: `pytest tests/`
Expected: PASS

- [ ] **Step 4: Commit final refactor**

```bash
git add src/vdiagent/server.py .env.example
git commit -m "refactor: implement smart global initialization for optional channels"
```
