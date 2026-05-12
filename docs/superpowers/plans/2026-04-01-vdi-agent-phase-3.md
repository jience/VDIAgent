# VDIAgent Implementation Plan: Phase 3 - Real Tool Binding & Knowledge Base

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform the VDIAgent into a fully functional ReAct-style agent with a comprehensive VDI toolset and expert reasoning.

**Architecture:** Use `langchain`'s `bind_tools` to connect the LLM to custom VDI tools. Implement specialized nodes for Tool execution and expert logic. Add User/Troubleshooting tools.

**Tech Stack:** Python 3.10+, LangChain, LangGraph, OpenAI/Anthropic LLMs.

---

### Task 1: Bind Provisioning Tool & Tool Execution Node

**Files:**
- Modify: `src/vdiagent/agent.py`
- Modify: `src/vdiagent/tools.py`

- [ ] **Step 1: Update AgentState and Node Logic**

```python
# In src/vdiagent/agent.py
from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, ToolMessage
from langgraph.prebuilt import ToolNode

# Update state to handle message accumulation properly
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], "Conversation history"]
    task_id: str

# Define real LLM node
def call_llm(state):
    model = ChatOpenAI(model="gpt-4o") # or user preferred
    model_with_tools = model.bind_tools([provision_desktops])
    response = model_with_tools.invoke(state["messages"])
    return {"messages": [response]}
```

- [ ] **Step 2: Add Tool Execution Node**

```python
# In src/vdiagent/agent.py
tool_node = ToolNode([provision_desktops])

def create_vdi_graph():
    # ...
    workflow.add_node("llm", call_llm)
    workflow.add_node("action", tool_node)
    
    workflow.set_entry_point("llm")
    
    # Logic: if LLM calls a tool -> action node -> back to LLM or wait
    def should_continue(state):
        last_message = state["messages"][-1]
        if last_message.tool_calls:
            # If it's the provisioning tool, we might want to pause
            return "action"
        return END

    workflow.add_conditional_edges("llm", should_continue)
    workflow.add_edge("action", "llm") # Return to LLM to summarize or pause
    # ... (Phase 2 interrupt logic remains)
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/agent.py
git commit -m "feat: bind tools to LLM and add tool execution node"
```

---

### Task 2: User & Terminal Management Tools

**Files:**
- Modify: `src/vdiagent/tools.py`
- Modify: `src/vdiagent/client.py`

- [ ] **Step 1: Implement User Management in Client**

```python
# In src/vdiagent/client.py
async def bind_user_to_desktop(self, user_id: str, desktop_id: str):
    return {"status": "success", "user": user_id, "desktop": desktop_id}

async def list_users(self):
    return [{"id": "user-1", "name": "Admin"}]
```

- [ ] **Step 2: Create User Tools**

```python
# In src/vdiagent/tools.py
@tool
async def bind_user(user_id: str, desktop_id: str):
    """Binds a user to a specific cloud desktop."""
    client = VDIClient(base_url="http://mock", token="test")
    return await client.bind_user_to_desktop(user_id, desktop_id)

@tool
async def list_vdi_users():
    """Returns a list of all VDI users."""
    client = VDIClient(base_url="http://mock", token="test")
    return await client.list_users()
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/tools.py src/vdiagent/client.py
git commit -m "feat: add user management tools"
```

---

### Task 3: Troubleshooting & Maintenance Tools

**Files:**
- Modify: `src/vdiagent/tools.py`
- Modify: `src/vdiagent/client.py`

- [ ] **Step 1: Implement Troubleshooting in Client**

```python
# In src/vdiagent/client.py
async def get_vm_status(self, desktop_id: str):
    return {"id": desktop_id, "status": "running", "spice_port": 5900}

async def restart_vm(self, desktop_id: str):
    return {"id": desktop_id, "action": "restart", "status": "pending"}
```

- [ ] **Step 2: Create Maintenance Tools**

```python
# In src/vdiagent/tools.py
@tool
async def check_desktop_status(desktop_id: str):
    """Checks the current status and SPICE config of a desktop."""
    client = VDIClient(base_url="http://mock", token="test")
    return await client.get_vm_status(desktop_id)

@tool
async def reboot_desktop(desktop_id: str):
    """Reboots a specific cloud desktop."""
    client = VDIClient(base_url="http://mock", token="test")
    return await client.restart_vm(desktop_id)
```

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/tools.py src/vdiagent/client.py
git commit -m "feat: add troubleshooting and maintenance tools"
```

---

### Task 4: Expert VDI Knowledge & System Prompt

**Files:**
- Modify: `src/vdiagent/agent.py`

- [ ] **Step 1: Define Expert System Prompt**

```python
VDI_SYSTEM_PROMPT = """You are a VDI Expert Agent for a custom Libvirt/SPICE platform.
Your expertise includes:
1. Desktop Provisioning: Creating batches of VMs.
2. User Management: Binding users to desktops.
3. Troubleshooting: Diagnosing SPICE protocol issues (USB redirection, display lag), network checks, and Libvirt VM states.
Always be concise. If an operation is asynchronous (like provisioning), inform the user that you are starting it and will notify them when complete."""

# Update call_llm to use the system prompt
def call_llm(state):
    from langchain_core.messages import SystemMessage
    model = ChatOpenAI(model="gpt-4o")
    tools = [provision_desktops, bind_user, list_vdi_users, check_desktop_status, reboot_desktop]
    model_with_tools = model.bind_tools(tools)
    
    messages = [SystemMessage(content=VDI_SYSTEM_PROMPT)] + state["messages"]
    response = model_with_tools.invoke(messages)
    return {"messages": [response]}
```

- [ ] **Step 2: Update all tests and verify**

Run: `pytest`
Expected: All tools are importable and registered in the graph.

- [ ] **Step 3: Commit**

```bash
git add src/vdiagent/agent.py
git commit -m "feat: add expert system prompt and register all tools"
```
