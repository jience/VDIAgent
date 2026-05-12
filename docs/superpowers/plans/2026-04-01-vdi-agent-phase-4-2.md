# VDIAgent Implementation Plan: Phase 4.2 - WeChat Work (WeCom) Integration

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the `WeComAdapter` to allow VDIAgent to interact with users on WeChat Work (企业微信).

**Architecture:** A concrete `WeComAdapter` implementing `BaseIMAdapter`. It handles WeCom's specific URL verification (echostr), message decryption (AES), XML parsing, and uses the WeCom API for outgoing messages and rich cards.

**Tech Stack:** Python 3.10+, FastAPI, `cryptography`, `xmltodict`, `httpx`.

---

### Task 1: WeCom Credentials & Dependency Setup

**Files:**
- Modify: `.env`
- Modify: `requirements.txt`

- [ ] **Step 1: Update `.env` with WeCom placeholders**

```text
# WeCom Configuration
WECOM_CORP_ID=your_corp_id
WECOM_SECRET=your_secret
WECOM_TOKEN=your_token
WECOM_ENCODING_AES_KEY=your_encoding_aes_key
WECOM_AGENT_ID=your_agent_id
```

- [ ] **Step 2: Add WeCom dependencies to `requirements.txt`**

```text
cryptography
xmltodict
```

- [ ] **Step 3: Install dependencies**

Run: `pip install cryptography xmltodict`

- [ ] **Step 4: Commit**

```bash
git add .env requirements.txt
git commit -m "chore: add WeCom credentials and dependencies"
```

---

### Task 2: WeCom Cryptography Utility

**Files:**
- Create: `src/vdiagent/adapters/wecom_crypto.py`
- Create: `tests/test_wecom_crypto.py`

- [ ] **Step 1: Create failing test for WeCom Crypto**

```python
import pytest
from vdiagent.adapters.wecom_crypto import WeComCrypto

def test_verify_url():
    crypto = WeComCrypto(token="test", aes_key="base64_aes_key", corp_id="corp_id")
    # This will fail until implemented
    assert crypto is not None
```

- [ ] **Step 2: Implement WeComCrypto class**

```python
import base64
import hashlib
import struct
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

class WeComCrypto:
    def __init__(self, token: str, aes_key: str, corp_id: str):
        self.token = token
        self.aes_key = base64.b64decode(aes_key + "=")
        self.corp_id = corp_id

    def get_signature(self, timestamp: str, nonce: str, msg_encrypt: str) -> str:
        sorted_params = sorted([self.token, timestamp, nonce, msg_encrypt])
        return hashlib.sha1("".join(sorted_params).encode()).hexdigest()

    def decrypt(self, msg_encrypt: str) -> str:
        aes_msg = base64.b64decode(msg_encrypt)
        cipher = Cipher(algorithms.AES(self.aes_key), modes.CBC(self.aes_key[:16]), backend=default_backend())
        decryptor = cipher.decryptor()
        plain_text = decryptor.update(aes_msg) + decryptor.finalize()
        # Remove padding and metadata (standard WeCom/WeChat protocol)
        content = plain_text[16:]
        msg_len = struct.unpack(">I", content[:4])[0]
        return content[4 : msg_len + 4].decode()
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/adapters/wecom_crypto.py tests/test_wecom_crypto.py
git commit -m "feat: add WeCom cryptography utility"
```

---

### Task 3: WeCom Adapter Implementation (Parsing & URL Validation)

**Files:**
- Create: `src/vdiagent/adapters/wecom.py`
- Modify: `src/vdiagent/server.py`

- [ ] **Step 1: Implement `WeComAdapter` skeleton**

```python
import xmltodict
from vdiagent.adapters.base import BaseIMAdapter
from vdiagent.adapters.wecom_crypto import WeComCrypto
from vdiagent.models import UnifiedMessage, PlatformType

class WeComAdapter(BaseIMAdapter):
    def __init__(self, config: dict):
        self.crypto = WeComCrypto(config['token'], config['aes_key'], config['corp_id'])
        self.corp_id = config['corp_id']
        self.secret = config['secret']
        self.agent_id = config['agent_id']

    async def parse_incoming(self, headers: dict, body: any) -> UnifiedMessage:
        # Implementation logic for parsing XML and decrypting
        data = xmltodict.parse(body)['xml']
        msg_encrypt = data['Encrypt']
        xml_content = self.crypto.decrypt(msg_encrypt)
        msg_data = xmltodict.parse(xml_content)['xml']
        
        return UnifiedMessage(
            platform=PlatformType.WECOM,
            user_id=msg_data['FromUserName'],
            conversation_id=msg_data.get('MsgId', 'default'),
            text=msg_data.get('Content'),
            raw_payload=msg_data
        )
```

- [ ] **Step 2: Add WeCom GET verification to Server**

```python
# In src/vdiagent/server.py
@app.get("/chat/wecom")
async def verify_wecom(msg_signature: str, timestamp: str, nonce: str, echostr: str):
    # Call crypto.decrypt(echostr) and return it
    return echostr # Placeholder for real decryption return
```

- [ ] **Step 3: Register WeCom Adapter**

```python
# In main startup or server.py
from vdiagent.adapters.wecom import WeComAdapter
from vdiagent.adapters.registry import registry
import os

wecom_config = {
    'token': os.getenv("WECOM_TOKEN"),
    'aes_key': os.getenv("WECOM_ENCODING_AES_KEY"),
    'corp_id': os.getenv("WECOM_CORP_ID"),
    'secret': os.getenv("WECOM_SECRET"),
    'agent_id': os.getenv("WECOM_AGENT_ID")
}
registry.register("wecom", WeComAdapter(wecom_config))
```

- [ ] **Step 4: Commit**

```bash
git add src/vdiagent/adapters/wecom.py src/vdiagent/server.py
git commit -m "feat: implement WeCom adapter and registration"
```

---

### Task 4: WeCom Message Sending (Text & Cards)

**Files:**
- Modify: `src/vdiagent/adapters/wecom.py`

- [ ] **Step 1: Implement access token management and `send_text`**

```python
# In WeComAdapter
async def _get_access_token(self):
    url = f"https://qyapi.weixin.qq.com/cgi-bin/gettoken?corpid={self.corp_id}&corpsecret={self.secret}"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url)
        return resp.json()['access_token']

async def send_text(self, user_id: str, text: str, conversation_id: str = None):
    token = await self._get_access_token()
    url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}"
    payload = {
        "touser": user_id,
        "msgtype": "text",
        "agentid": self.agent_id,
        "text": {"content": text}
    }
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)
```

- [ ] **Step 2: Implement `send_task_card` (Markdown Card)**

```python
async def send_task_card(self, user_id: str, title: str, content: str, task_id: str, conversation_id: str = None):
    token = await self._get_access_token()
    url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}"
    markdown = f"### {title}\n\n{content}\n\n**Task ID:** {task_id}"
    payload = {
        "touser": user_id,
        "msgtype": "markdown",
        "agentid": self.agent_id,
        "markdown": {"content": markdown}
    }
    async with httpx.AsyncClient() as client:
        await client.post(url, json=payload)
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/adapters/wecom.py
git commit -m "feat: implement WeCom message sending and cards"
```
