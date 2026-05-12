# VDIAgent i18n 多语言支持实施计划 (Phase 7.2)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现全系统单一语言切换支持 (zh_CN, en_US)，涵盖 Backend Agent、IM Adapters 和 Web UI。

**Architecture:** 采用集中式翻译字典架构，通过环境变量 `DEFAULT_LANGUAGE` 驱动，后端提供 I18n API 供前端同步文案。

**Tech Stack:** Python, FastAPI, React, LangGraph.

---

### Task 1: 核心 i18n 字典与工具函数

**Files:**
- Create: `src/vdiagent/i18n.py`
- Test: `tests/test_i18n.py`

- [ ] **Step 1: 编写失败的测试**

```python
import pytest
import os
from vdiagent.i18n import get_i18n_text

def test_get_i18n_text_default_zh():
    os.environ["DEFAULT_LANGUAGE"] = "zh_CN"
    assert get_i18n_text("web_placeholder") == "请输入消息..."

def test_get_i18n_text_en():
    os.environ["DEFAULT_LANGUAGE"] = "en_US"
    assert get_i18n_text("web_placeholder") == "Type a message..."
```

- [ ] **Step 2: 运行测试并验证失败**

运行: `export PYTHONPATH=src && .venv/bin/pytest tests/test_i18n.py`
预期: FAIL (ModuleNotFoundError)

- [ ] **Step 3: 编写最小实现**

```python
import os

TRANSLATIONS = {
    "zh_CN": {
        "agent_system_prompt": "你是一个专业的 VDI (虚拟桌面) 助手。请严格使用简体中文回复用户。",
        "im_alert_title": "🚨 VDI 系统告警",
        "im_approval_title": "🛡️ VDI 操作审批",
        "im_btn_approve": "同意",
        "im_btn_reject": "拒绝",
        "web_placeholder": "请输入消息...",
        "web_connecting": "正在连接...",
        "web_new_chat": "新对话",
        "report_title": "## 📊 VDI 系统检查报告",
        "report_active_vms": "活跃虚拟机",
        "report_hosts": "### 🖥️ 宿主机节点",
        "report_storage": "### 💾 存储",
        "report_usage": "已用"
    },
    "en_US": {
        "agent_system_prompt": "You are a professional VDI (Virtual Desktop Infrastructure) assistant. Please strictly respond in English.",
        "im_alert_title": "🚨 VDI System Alert",
        "im_approval_title": "🛡️ VDI Approval Request",
        "im_btn_approve": "Approve",
        "im_btn_reject": "Reject",
        "web_placeholder": "Type a message...",
        "web_connecting": "Connecting...",
        "web_new_chat": "New Chat",
        "report_title": "## 📊 VDI System Inspection Report",
        "report_active_vms": "Active VMs",
        "report_hosts": "### 🖥️ Host Nodes",
        "report_storage": "### 💾 Storage",
        "report_usage": "Usage"
    }
}

def get_i18n_text(key: str) -> str:
    lang = os.getenv("DEFAULT_LANGUAGE", "zh_CN")
    return TRANSLATIONS.get(lang, TRANSLATIONS["zh_CN"]).get(key, key)

def get_all_translations():
    lang = os.getenv("DEFAULT_LANGUAGE", "zh_CN")
    return {"lang": lang, "translations": TRANSLATIONS.get(lang, TRANSLATIONS["zh_CN"])}
```

- [ ] **Step 4: 运行测试并验证通过**

运行: `export PYTHONPATH=src && .venv/bin/pytest tests/test_i18n.py`
预期: PASS

- [ ] **Step 5: 提交**

```bash
git add src/vdiagent/i18n.py tests/test_i18n.py
git commit -m "feat: add i18n dictionary and utility functions"
```

---

### Task 2: 后端 Agent 与工具报告国际化

**Files:**
- Modify: `src/vdiagent/agent.py`
- Modify: `src/vdiagent/tools.py`

- [ ] **Step 1: 修改 `agent.py` 动态注入提示词**

```python
from vdiagent.i18n import get_i18n_text

# In agent.py, replace VDI_SYSTEM_PROMPT with a dynamic version
def get_vdi_system_prompt():
    base_prompt = """You are a VDI Expert Agent for a custom Libvirt/SPICE platform.
Your expertise includes:
1. Desktop Provisioning: Creating batches of VMs.
2. User Management: Binding users to desktops.
3. Troubleshooting: Diagnosing SPICE protocol issues (USB redirection, display lag), network checks, and Libvirt VM states.
4. System Inspection: Generating health reports for hosts and storage.
Always be concise. If an operation is asynchronous (like provisioning), inform the user that you are starting it and will notify them when complete. 
Always use Markdown for reports to ensure they render well on IM platforms."""
    lang_instruction = get_i18n_text("agent_system_prompt")
    return f"{base_prompt}\n\n{lang_instruction}"

# In call_llm function
# messages = [SystemMessage(content=get_vdi_system_prompt())] + state["messages"]
```

- [ ] **Step 2: 修改 `tools.py` 中的 `inspect_system`**

```python
from vdiagent.i18n import get_i18n_text

@tool
async def inspect_system():
    # ... stats extraction ...
    report = get_i18n_text("report_title") + "\n\n"
    report += f"**{get_i18n_text('report_active_vms')}:** {stats['active_vms']}\n\n"
    
    report += get_i18n_text("report_hosts") + "\n"
    for host in stats['hosts']:
        status_icon = "✅" if host['cpu'] < 80 else "⚠️"
        report += f"- {host['id']}: CPU {host['cpu']}% | MEM {host['mem']}% | {status_icon} {host['status']}\n"
        
    report += f"\n" + get_i18n_text("report_storage") + "\n"
    report += f"- Status: {stats['storage']['health'].upper()}\n"
    report += f"- {get_i18n_text('report_usage')}: {stats['storage']['used_gb']}GB / {stats['storage']['total_gb']}GB"
    
    return report
```

- [ ] **Step 3: 提交**

```bash
git add src/vdiagent/agent.py src/vdiagent/tools.py
git commit -m "feat: localize Agent prompt and system report"
```

---

### Task 3: IM 适配器国际化重构

**Files:**
- Modify: `src/vdiagent/adapters/wecom.py`
- Modify: `src/vdiagent/adapters/dingtalk.py`
- Modify: `src/vdiagent/adapters/lark.py`

- [ ] **Step 1: 替换 WeCom 适配器中的文本**

```python
from vdiagent.i18n import get_i18n_text

# In send_alert_card
markdown = f"## {get_i18n_text('im_alert_title')} ({level})\n\n**{title}**\n\n{content}\n\n**Target:** {target_id}"

# In send_approval_card
"main_title": {"title": get_i18n_text("im_approval_title")},
"button_list": [
    {"text": get_i18n_text("im_btn_approve"), "style": 1, "key": f"approve:{thread_id}"},
    {"text": get_i18n_text("im_btn_reject"), "style": 2, "key": f"reject:{thread_id}"}
]
```

- [ ] **Step 2: 替换 DingTalk 适配器中的文本**

- [ ] **Step 3: 替换 Lark 适配器中的文本**

- [ ] **Step 4: 提交**

```bash
git add src/vdiagent/adapters/
git commit -m "feat: localized IM adapter cards and buttons"
```

---

### Task 5: 后端 API 扩展与前端适配

**Files:**
- Modify: `src/vdiagent/server.py`
- Modify: `src/vdiagent/web/src/App.tsx`
- Modify: `src/vdiagent/web/src/components/ChatWidget.tsx`
- Modify: `src/vdiagent/web/src/components/ChatPortal.tsx`

- [ ] **Step 1: 在 `server.py` 中增加 `/api/v1/i18n` 接口**

```python
from vdiagent.i18n import get_all_translations

@app.get("/api/v1/i18n")
async def list_i18n_translations():
    return get_all_translations()
```

- [ ] **Step 2: 在前端 `App.tsx` 中拉取并注入翻译**

(实现一个简单的翻译状态管理)

- [ ] **Step 3: 替换前端组件中的硬编码文本**

- [ ] **Step 4: 提交并完成 Phase 7.2**

```bash
git add src/vdiagent/server.py src/vdiagent/web/
git commit -m "feat: complete full-system i18n integration"
```
