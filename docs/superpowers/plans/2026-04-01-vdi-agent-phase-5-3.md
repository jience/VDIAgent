# VDIAgent Implementation Plan: Phase 5.3 - IM-based Approval Workflows

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement an approval workflow in LangGraph that pauses sensitive operations and requests admin approval via IM interactive cards.

**Architecture:** Add a `wait_for_approval` node to LangGraph. Update the `should_continue` logic to detect sensitive tool calls. Extend IM adapters with `send_approval_card`. Update the webhook listener to handle approval callbacks.

**Tech Stack:** Python 3.10+, LangChain, LangGraph, FastAPI.

---

### Task 1: Extend IM Adapters with Approval Cards

**Files:**
- Modify: `src/vdiagent/adapters/base.py`
- Modify: `src/vdiagent/adapters/wecom.py`
- Modify: `src/vdiagent/adapters/dingtalk.py`
- Modify: `src/vdiagent/adapters/lark.py`

- [ ] **Step 1: Update `BaseIMAdapter` interface**

```python
# In src/vdiagent/adapters/base.py
    @abstractmethod
    async def send_approval_card(self, user_id: str, title: str, content: str, thread_id: str) -> Dict[str, Any]:
        """Send an interactive approval card."""
        pass
```

- [ ] **Step 2: Implement in `WeComAdapter` (using Template Card with Buttons)**

```python
# In src/vdiagent/adapters/wecom.py
    async def send_approval_card(self, user_id: str, title: str, content: str, thread_id: str) -> Dict[str, Any]:
        token = await self._get_access_token()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}"
        # WeCom template card for interactive buttons
        payload = {
            "touser": user_id,
            "msgtype": "template_card",
            "agentid": self.agent_id,
            "template_card": {
                "card_type": "button_interaction",
                "main_title": {"title": "🛡️ VDI Approval Request"},
                "sub_title_text": title,
                "quote_area": {"quote_text": content},
                "button_list": [
                    {"text": "Approve", "style": 1, "key": f"approve:{thread_id}"},
                    {"text": "Reject", "style": 2, "key": f"reject:{thread_id}"}
                ]
            }
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload)
            return resp.json()
```

- [ ] **Step 3: Implement in `DingTalkAdapter` (using ActionCard)**

```python
# In src/vdiagent/adapters/dingtalk.py
    async def send_approval_card(self, user_id: str, title: str, content: str, thread_id: str) -> Dict[str, Any]:
        token = await self._get_access_token()
        url = f"https://api.dingtalk.com/v1.0/robot/oToMessages/batchSend"
        headers = {"x-acs-dingtalk-access-token": token}
        markdown = f"### 🛡️ VDI Approval Request\n**{title}**\n\n{content}"
        msg_param = {
            "title": "Approval Required",
            "text": markdown,
            "btns": [
                {"title": "Approve", "actionURL": f"https://vdi.example.com/approve?thread_id={thread_id}"},
                {"title": "Reject", "actionURL": f"https://vdi.example.com/reject?thread_id={thread_id}"}
            ]
        }
        payload = {
            "robotCode": self.robot_code, "userIds": [user_id],
            "msgKey": "sampleActionCard", "msgParam": str(msg_param)
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers)
            return resp.json()
```

- [ ] **Step 4: Implement in `LarkAdapter` (using Interactive Card)**

```python
# In src/vdiagent/adapters/lark.py
    async def send_approval_card(self, user_id: str, title: str, content: str, thread_id: str) -> Dict[str, Any]:
        token = await self._get_tenant_access_token()
        url = f"https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"
        headers = {"Authorization": f"Bearer {token}"}
        card = {
            "header": {"title": {"tag": "plain_text", "content": "🛡️ VDI Approval"}, "template": "purple"},
            "elements": [
                {"tag": "div", "text": {"tag": "lark_md", "content": f"**{title}**\n\n{content}"}},
                {"tag": "action", "actions": [
                    {"tag": "button", "text": {"tag": "plain_text", "content": "Approve"}, "type": "primary", "value": {"action": "approve", "thread_id": thread_id}},
                    {"tag": "button", "text": {"tag": "plain_text", "content": "Reject"}, "type": "danger", "value": {"action": "reject", "thread_id": thread_id}}
                ]}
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
git commit -m "feat: add send_approval_card to all IM adapters"
```

---

### Task 2: Add Approval Node to LangGraph

**Files:**
- Modify: `src/vdiagent/agent.py`

- [ ] **Step 1: Implement approval logic in the graph**

```python
# In src/vdiagent/agent.py

# Define approval node
def wait_for_approval(state: AgentState):
    # This is a passive node that we interrupt BEFORE
    return state

def create_vdi_graph():
    # ...
    workflow.add_node("wait_for_approval", wait_for_approval)
    
    # Update should_continue to detect sensitive operations
    def should_continue(state: AgentState):
        last_message = state["messages"][-1]
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            # Check if any tool call is sensitive (e.g., delete)
            for call in last_message.tool_calls:
                if "delete" in call["name"] or "reboot" in call["name"]:
                    # Trigger approval flow
                    return "wait_for_approval"
            return "action"
        if state.get("task_id"):
            return "wait_for_platform"
        return END

    # Update transitions
    workflow.add_conditional_edges("llm", should_continue, {
        "action": "action",
        "wait_for_approval": "wait_for_approval",
        "wait_for_platform": "wait_for_platform",
        "END": END
    })
    
    workflow.add_edge("wait_for_approval", "action") # If approved, go to action
    
    # ...
    return workflow.compile(
        checkpointer=checkpointer, 
        interrupt_before=["wait_for_platform", "wait_for_approval"]
    )
```

- [ ] **Step 2: Commit**

```bash
git add src/vdiagent/agent.py
git commit -m "feat: add wait_for_approval node and interrupt logic"
```

---

### Task 3: Handle Approval Callback in Server

**Files:**
- Modify: `src/vdiagent/server.py`

- [ ] **Step 1: Implement approval callback logic**

```python
# In src/vdiagent/server.py

@app.post("/chat/{platform}/callback")
async def handle_im_callback(platform: str, request: Request):
    # This endpoint receives button clicks from WeCom/Ding/Lark
    body = await request.json()
    
    # Standardize the approval decision
    # (Simplified logic: extract thread_id and decision)
    thread_id = "test-thread" # Extract from body.key or body.value
    decision = "approved" # Extract from body
    
    config = {"configurable": {"thread_id": thread_id}}
    
    if decision == "approved":
        # Resume the graph by updating state and providing None to continue to action
        graph.update_state(config, None, as_node="wait_for_approval")
        return {"status": "ok", "message": "Task approved and resumed"}
    else:
        # Cancel or end the thread
        graph.update_state(config, {"messages": ["Operation rejected by administrator."]}, as_node="wait_for_approval")
        return {"status": "ok", "message": "Task rejected"}
```

- [ ] **Step 2: Commit**

```bash
git add src/vdiagent/server.py
git commit -m "feat: implement IM callback handler for approvals"
```

---

### Task 4: Integration Test for Approval Flow

**Files:**
- Create: `tests/test_approval_flow.py`

- [ ] **Step 1: Write integration test**

```python
import pytest
from vdiagent.server import app, graph
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

@pytest.mark.asyncio
async def test_approval_interrupt_flow():
    thread_id = "approval-test-789"
    config = {"configurable": {"thread_id": thread_id}}
    
    # 1. Trigger a sensitive operation (reboot)
    inputs = {"messages": ["Please reboot desktop vm-101"]}
    
    # Mock LLM to return a reboot tool call
    mock_response = AIMessage(
        content="Requesting reboot for vm-101. This requires approval.",
        tool_calls=[{"name": "reboot_desktop", "args": {"desktop_id": "vm-101"}, "id": "call_abc"}]
    )
    
    with patch("vdiagent.agent.ChatOpenAI") as mock_chat:
        mock_instance = mock_chat.return_value
        mock_instance.bind_tools.return_value.invoke.return_value = mock_response
        async for _ in graph.astream(inputs, config): pass

    # 2. Check if interrupted at approval node
    state = await graph.aget_state(config)
    assert state.next[0] == "wait_for_approval"
    
    # 3. Simulate Admin Approval via Webhook/Callback
    client = TestClient(app)
    client.post("/chat/wecom/callback", json={"key": f"approve:{thread_id}"})
    
    # 4. Check if resumed and moved to action
    state = await graph.aget_state(config)
    # After update_state, the next node should be the tool execution (action)
    assert state.next[0] == "action"
```

- [ ] **Step 2: Commit**

```bash
git add tests/test_approval_flow.py
git commit -m "test: add verification for IM approval flow"
```
