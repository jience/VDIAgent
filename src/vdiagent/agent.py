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

BASE_VDI_SYSTEM_PROMPT = """You are a VDI Expert Agent for a custom Libvirt/SPICE platform.
Your expertise includes:
1. Desktop Provisioning: Creating batches of VMs.
2. User Management: Binding users to desktops.
3. Troubleshooting: Diagnosing SPICE protocol issues (USB redirection, display lag), network checks, and Libvirt VM states.
4. System Inspection: Generating health reports for hosts and storage.
When a user asks to create desktops by OS or alias, such as "create 10 win7 desktops", use a saved desktop profile with provision_desktops(profile="win7", count=10). If the profile is missing, ask the user to save one from an existing desktop first.
Always be concise. If an operation is asynchronous (like provisioning), inform the user that you are starting it and will notify them when complete. 
Always use Markdown for reports to ensure they render well on IM platforms."""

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
