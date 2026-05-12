import pytest
import os
from unittest.mock import patch, MagicMock
from vdiagent.server import app, graph
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

@pytest.mark.asyncio
async def test_async_provisioning_flow():
    # Clear proxy to avoid issues
    with patch.dict(os.environ, {"http_proxy": "", "https_proxy": "", "all_proxy": ""}):
        thread_id = "test-thread-456"
        config = {"configurable": {"thread_id": thread_id}}
    
        # 1. Trigger provisioning
        inputs = {"messages": [("user", "Create 10 desktops")]}
    
        # Response 1: Tool Call
        mock_resp_1 = AIMessage(
            content="Starting provisioning...",
            tool_calls=[{
                "name": "provision_desktops",
                "args": {"count": 10, "template": "win10"},
                "id": "call_123"
            }]
        )
        # Response 2: Normal Message (after tool execution)
        mock_resp_2 = AIMessage(content="I have started the task.")

        with patch("vdiagent.llm_factory.LLMFactory.get_llm") as mock_get_llm:
            mock_instance = MagicMock()
            mock_get_llm.return_value = mock_instance
            
            # The invoke call happens once for tool, then again after tool returns
            # But wait, should_continue checks task_id and interrupts before wait_for_platform
            mock_instance.bind_tools.return_value.invoke.side_effect = [mock_resp_1, mock_resp_2]
    
            # Process initial events
            async for event in graph.astream(inputs, config):
                pass
    
        # Check that we reached the interrupt point
        state = await graph.aget_state(config)
        assert len(state.next) > 0
        assert state.next[0] == "wait_for_platform"
        assert state.values.get("task_id") == "task-123"
    
        # 2. Simulate Webhook
        client = TestClient(app)
        response = client.post("/webhook", json={"task_id": thread_id, "status": "completed"})
        assert response.status_code == 200
    
        # 3. Check if resumed and completed
        state = await graph.aget_state(config)
        messages = state.values["messages"]
        
        found = False
        for m in messages:
            content = m if isinstance(m, str) else getattr(m, 'content', str(m))
            if "completed" in content:
                found = True
                break
        assert found
