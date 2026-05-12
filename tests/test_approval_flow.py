import pytest
import os
from unittest.mock import patch, MagicMock
from vdiagent.server import app, graph, agent_service
from vdiagent.models import UnifiedEvent, PlatformType, IMEventType
from langchain_core.messages import AIMessage

@pytest.mark.asyncio
async def test_approval_interrupt_flow():
    # Clear proxy to avoid issues
    with patch.dict(os.environ, {"http_proxy": "", "https_proxy": "", "all_proxy": ""}):
        thread_id = "approval-test-789"
        config = {"configurable": {"thread_id": f"wecom:{thread_id}"}}
        
        # 1. Trigger a sensitive operation (reboot)
        inputs = {"messages": [("user", "Please reboot desktop vm-101")]}
        
        # Response 1: Tool Call (Sensitive)
        mock_resp_1 = AIMessage(
            content="Requesting reboot for vm-101. This requires approval.",
            tool_calls=[{"name": "reboot_desktop", "args": {"desktop_id": "vm-101"}, "id": "call_abc"}]
        )
        # Response 2: Normal Message (after approval and tool execution)
        mock_resp_2 = AIMessage(content="Desktop rebooted.")

        with patch("vdiagent.llm_factory.LLMFactory.get_llm") as mock_get_llm:
            mock_instance = MagicMock()
            mock_get_llm.return_value = mock_instance
            mock_instance.bind_tools.return_value.invoke.side_effect = [mock_resp_1, mock_resp_2]
            
            # Process events until it hits the interrupt
            async for event in graph.astream(inputs, config):
                pass

        # 2. Check if interrupted at approval node
        state = await graph.aget_state(config)
        assert len(state.next) > 0
        assert state.next[0] == "wait_for_approval"
        
        # 3. Simulate Admin Approval via Unified Event
        event = UnifiedEvent(
            platform=PlatformType.WECOM,
            event_type=IMEventType.CALLBACK,
            user_id="admin_123",
            conversation_id=thread_id,
            callback_key="approve",
            raw_payload={}
        )
        
        # Patch gateway and LLM factory for the resume part
        with patch("vdiagent.agent_service.gateway.send_response") as mock_send:
            # Important: Use the same mock instance to keep the side_effect state
            with patch("vdiagent.llm_factory.LLMFactory.get_llm") as mock_get_llm_resume:
                mock_get_llm_resume.return_value = mock_instance
                await agent_service.process_event(event)
                mock_send.assert_called()
        
        # 4. Check if completed
        state = await graph.aget_state(config)
        # It should have finished the flow (no next nodes)
        assert len(state.next) == 0
