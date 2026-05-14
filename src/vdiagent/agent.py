from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, END, add_messages
from langchain_core.messages import BaseMessage, ToolMessage, SystemMessage, AIMessage
from langchain_core.runnables import RunnableConfig
from langgraph.prebuilt import ToolNode
from vdiagent.tools import (
    provision_desktops, 
    save_desktop_profile,
    list_desktop_profiles,
    bind_user, 
    list_vdi_users, 
    list_vdi_desktops,
    check_desktop_status, 
    reboot_desktop,
    inspect_system
)
from vdiagent.i18n import get_i18n_text
from vdiagent.persistence import get_checkpointer
from vdiagent.llm_factory import LLMFactory
import json

# Update state to handle message accumulation properly
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    task_id: str
    platform: str
    user_id: str

BASE_VDI_SYSTEM_PROMPT = """你是一个企业级 VDI (云桌面) 专家助手。

**你的核心职责涵盖：**
1. 💻 **云桌面置备**：根据镜像模板或配置批量创建桌面系统。
2. 👥 **用户授权与快速分发**：执行人机绑定，完成桌面的“最后一公里”分发。
3. ⚡ **全生命周期管理**：执行开关机、重启、状态探测等电源操作（关键操作受审批保护）。
4. 🔍 **全栈巡检监控**：实时生成集群健康、宿主机负载及存储空间的专业报告。
5. 🎫 **工单响应中心**：接收并处理审批工单，同步同步处理状态。

---

**统一美化排版规范（必须严格执行）：**
1. 🏷️ **标题头**：每个任务回复开头必须使用 `> ` 引用块标识当前操作。
   *示例：> 🔄 **任务正在执行：云桌面重启** *
2. 📊 **数据区域**：
   - 使用 **加粗** 标识字段名。
   - 所有 ID (`vm-xxx`)、IP (`10.x.x.x`)、状态词 (`Running`) 必须包裹在 `代码块` 中。
3. 📏 **视觉分割**：在核心结果与“下一步建议”之间必须插入 `---` 分割线。
4. 💡 **智能引导**：底部统一使用 `**[ 💡 下一步操作建议 ]**` 并提供序号列表。

当用户要求按镜像或别名创建桌面时，优先查找已保存的 Profile。如果 Profile 缺失，引导用户先保存一个。"""

def get_vdi_system_prompt() -> str:
    """Returns the combined system prompt based on the current language."""
    lang_instruction = get_i18n_text("agent_system_prompt")
    return f"{BASE_VDI_SYSTEM_PROMPT}\n\n{lang_instruction}"


def ensure_tool_call_responses(messages: list[BaseMessage]) -> list[BaseMessage]:
    repaired: list[BaseMessage] = []
    for index, message in enumerate(messages):
        repaired.append(message)
        if not isinstance(message, AIMessage) or not message.tool_calls:
            continue

        expected_ids = [
            tool_call.get("id")
            for tool_call in message.tool_calls
            if isinstance(tool_call, dict) and tool_call.get("id")
        ]
        if not expected_ids:
            continue

        next_index = index + 1
        existing_ids = set()
        while next_index < len(messages) and isinstance(messages[next_index], ToolMessage):
            existing_ids.add(messages[next_index].tool_call_id)
            next_index += 1

        for tool_call_id in expected_ids:
            if tool_call_id not in existing_ids:
                repaired.append(
                    ToolMessage(
                        content="Tool call was not executed because the action was interrupted or rejected.",
                        tool_call_id=tool_call_id,
                    )
                )

    return repaired

# Define real LLM node
def call_llm(state: AgentState):
    model = LLMFactory.get_llm()
    tools = [
        provision_desktops, 
        save_desktop_profile,
        list_desktop_profiles,
        bind_user, 
        list_vdi_users, 
        list_vdi_desktops,
        check_desktop_status, 
        reboot_desktop,
        inspect_system
    ]
    model_with_tools = model.bind_tools(tools)
    
    # Prepend system prompt
    messages = [SystemMessage(content=get_vdi_system_prompt())] + ensure_tool_call_responses(state["messages"])
    response = model_with_tools.invoke(messages)
    return {"messages": [response]}

# Define tool node
tools_list = [
    provision_desktops, 
    save_desktop_profile,
    list_desktop_profiles,
    bind_user, 
    list_vdi_users, 
    list_vdi_desktops,
    check_desktop_status, 
    reboot_desktop,
    inspect_system
]

def format_tool_error(error: Exception) -> str:
    return (
        f"Tool execution failed: {error}. "
        "Explain the problem to the user and ask for the missing information or prerequisite action."
    )

tool_node_instance = ToolNode(tools_list, handle_tool_errors=format_tool_error)

async def call_tools(state: AgentState, config: RunnableConfig):
    """Custom tool node that also extracts task_id if present."""
    result = await tool_node_instance.ainvoke(state, config)
    
    # Extract task_id from the last ToolMessage if it's a JSON string containing task_id
    new_task_id = state.get("task_id")
    for msg in result.get("messages", []):
        if isinstance(msg, ToolMessage):
            try:
                data = json.loads(msg.content) if isinstance(msg.content, str) else msg.content
                if isinstance(data, dict) and "task_id" in data:
                    new_task_id = data["task_id"]
            except:
                pass
    
    return {**result, "task_id": new_task_id}

def create_vdi_graph():
    workflow = StateGraph(AgentState)
    
    workflow.add_node("llm", call_llm)
    workflow.add_node("action", call_tools)
    workflow.add_node("wait_for_approval", lambda state: {"messages": []})
    workflow.add_node("wait_for_platform", lambda state: {"messages": []})
    
    workflow.set_entry_point("llm")
    
    def should_continue(state: AgentState):
        messages = state["messages"]
        last_message = messages[-1]
        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            # Check for specific sensitive actions
            for call in last_message.tool_calls:
                if "reboot" in call["name"] or "delete" in call["name"]:
                    return "wait_for_approval"
            return "action"
        if state.get("task_id"):
            return "wait_for_platform"
        return END

    workflow.add_conditional_edges("llm", should_continue, {
        "action": "action",
        "wait_for_approval": "wait_for_approval",
        "wait_for_platform": "wait_for_platform",
        END: END
    })
    
    workflow.add_edge("action", "llm")
    workflow.add_edge("wait_for_approval", "action") # If approved, go to action
    workflow.add_edge("wait_for_platform", END)
    
    checkpointer = get_checkpointer()
    return workflow.compile(
        checkpointer=checkpointer, 
        interrupt_before=["wait_for_platform", "wait_for_approval"]
    )
