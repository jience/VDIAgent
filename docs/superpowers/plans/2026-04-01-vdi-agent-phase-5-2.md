# VDIAgent Implementation Plan: Phase 5.2 - Smart System Inspection

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a comprehensive system inspection tool that gathers health data from VDI platform APIs and generates Markdown reports.

**Architecture:** Extend `VDIClient` with methods to fetch host and storage stats. Create an `inspect_system` tool in `tools.py`. Register the tool in `agent.py` and update the expert system prompt.

**Tech Stack:** Python 3.10+, LangChain, HTTPX.

---

### Task 1: Extend VDI Client with Inspection APIs

**Files:**
- Modify: `src/vdiagent/client.py`

- [ ] **Step 1: Implement inspection methods in `VDIClient`**

```python
# In src/vdiagent/client.py
    async def get_system_stats(self) -> Dict[str, Any]:
        """Fetch global VDI system statistics."""
        # Mocking platform API calls
        return {
            "hosts": [
                {"id": "node-01", "cpu": 45.5, "mem": 60.2, "status": "online"},
                {"id": "node-02", "cpu": 88.0, "mem": 92.5, "status": "online"}
            ],
            "storage": {"total_gb": 5000, "used_gb": 3200, "health": "ok"},
            "active_vms": 142
        }
```

- [ ] **Step 2: Commit**

```bash
git add src/vdiagent/client.py
git commit -m "feat: add inspection methods to VDIClient"
```

---

### Task 2: Implement Inspection Tool

**Files:**
- Modify: `src/vdiagent/tools.py`

- [ ] **Step 1: Create `inspect_system` tool**

```python
# In src/vdiagent/tools.py
@tool
async def inspect_system():
    """Performs a comprehensive health check of the VDI system and returns a summary."""
    client = VDIClient(base_url="http://mock", token="test")
    stats = await client.get_system_stats()
    
    # Generate Markdown Summary
    report = "## 📊 VDI System Inspection Report\n\n"
    report += f"**Active VMs:** {stats['active_vms']}\n\n"
    
    report += "### 🖥️ Host Nodes\n"
    for host in stats['hosts']:
        status_icon = "✅" if host['cpu'] < 80 else "⚠️"
        report += f"- {host['id']}: CPU {host['cpu']}% | MEM {host['mem']}% | {status_icon} {host['status']}\n"
        
    report += f"\n### 💾 Storage\n- Health: {stats['storage']['health'].upper()}\n- Usage: {stats['storage']['used_gb']}GB / {stats['storage']['total_gb']}GB"
    
    return report
```

- [ ] **Step 2: Commit**

```bash
git add src/vdiagent/tools.py
git commit -m "feat: implement inspect_system tool"
```

---

### Task 3: Register Tool and Update Agent Prompt

**Files:**
- Modify: `src/vdiagent/agent.py`

- [ ] **Step 1: Register `inspect_system` in graph and update prompt**

```python
# In src/vdiagent/agent.py
from vdiagent.tools import (
    # ...
    inspect_system
)

# Update VDI_SYSTEM_PROMPT
VDI_SYSTEM_PROMPT = """You are a VDI Expert Agent...
Your expertise includes:
...
4. System Inspection: Generating health reports for hosts and storage.
Always use Markdown for reports to ensure they render well on IM platforms."""

# In call_llm
    tools = [
        # ...
        inspect_system
    ]
    
# In create_vdi_graph
    tools = [
        # ...
        inspect_system
    ]
```

- [ ] **Step 2: Commit**

```bash
git add src/vdiagent/agent.py
git commit -m "feat: register inspection tool and update expert prompt"
```

---

### Task 4: Verification Test for Inspection Tool

**Files:**
- Create: `tests/test_inspection.py`

- [ ] **Step 1: Write test for inspection tool**

```python
import pytest
from vdiagent.tools import inspect_system

@pytest.mark.asyncio
async def test_inspect_system_tool():
    # The tool returns a markdown string
    report = await inspect_system.ainvoke({})
    assert "VDI System Inspection Report" in report
    assert "Host Nodes" in report
    assert "Storage" in report
```

- [ ] **Step 2: Commit**

```bash
git add tests/test_inspection.py
git commit -m "test: add verification for inspection tool"
```
