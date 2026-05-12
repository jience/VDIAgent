import asyncio

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.runtime import CONF, CONFIG_KEY_RUNTIME, Runtime

from vdiagent.agent import call_tools, create_vdi_graph, ensure_tool_call_responses

def test_graph_initialization():
    graph = create_vdi_graph()
    assert graph is not None


def test_ensure_tool_call_responses_inserts_missing_tool_message_before_next_human():
    messages = [
        AIMessage(
            content="Need approval",
            tool_calls=[
                {"name": "reboot_desktop", "args": {"desktop_id": "vm-1"}, "id": "call-1"}
            ],
        ),
        HumanMessage(content="当前平台有多少用户"),
    ]

    repaired = ensure_tool_call_responses(messages)

    assert isinstance(repaired[1], ToolMessage)
    assert repaired[1].tool_call_id == "call-1"
    assert repaired[2] is messages[1]


def test_ensure_tool_call_responses_does_not_duplicate_existing_tool_message():
    tool_message = ToolMessage(content="done", tool_call_id="call-1")
    messages = [
        AIMessage(
            content="Calling tool",
            tool_calls=[
                {"name": "list_vdi_users", "args": {}, "id": "call-1"}
            ],
        ),
        tool_message,
        HumanMessage(content="继续"),
    ]

    repaired = ensure_tool_call_responses(messages)

    assert repaired == messages


def test_call_tools_returns_tool_message_for_missing_desktop_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(tmp_path / "profiles.json"))
    state = {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "provision_desktops",
                        "args": {"profile": "ubuntu22.04", "count": 1},
                        "id": "call-1",
                    }
                ],
            )
        ],
        "task_id": "",
        "platform": "lark",
        "user_id": "user-1",
    }

    result = asyncio.run(call_tools(state, {CONF: {CONFIG_KEY_RUNTIME: Runtime()}}))

    assert len(result["messages"]) == 1
    assert isinstance(result["messages"][0], ToolMessage)
    assert result["messages"][0].tool_call_id == "call-1"
    assert "Desktop profile not found: ubuntu22.04" in result["messages"][0].content
