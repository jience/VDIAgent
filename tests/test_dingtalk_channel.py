import pytest
import json
from unittest.mock import MagicMock, patch
from vdiagent.channels.dingtalk import DingTalkChannel, DingTalkClient
from vdiagent.models import PlatformType, UnifiedResponse, ResponseType, UnifiedEvent, IMEventType

@pytest.fixture
def dingtalk_channel():
    config = {
        'app_key': "test_app_key",
        'app_secret': "test_app_secret",
        'robot_code': "test_robot_code"
    }
    return DingTalkChannel(config)

@pytest.mark.asyncio
async def test_send_text(dingtalk_channel):
    mock_resp = {"errcode": 0, "errmsg": "ok"}
    
    response = UnifiedResponse(
        response_type=ResponseType.TEXT,
        content="hello dingtalk"
    )
    
    # Mock the internal client's post_message method
    with patch.object(DingTalkClient, "post_message", return_value=mock_resp) as mock_post:
        resp = await dingtalk_channel.send("user_123", response)
        assert resp == mock_resp
        mock_post.assert_called_once_with("user_123", response)


@pytest.mark.asyncio
async def test_send_task_card(dingtalk_channel):
    mock_resp = {"errcode": 0, "errmsg": "ok"}

    response = UnifiedResponse(
        response_type=ResponseType.TASK_CARD,
        title="审批待处理",
        content="流程ID: workflow-1",
        buttons=[
            {"title": "批准", "key": "platform_workflow:approval:workflow-1"},
            {"title": "驳回", "key": "platform_workflow:reject:workflow-1"},
        ],
    )

    with patch.object(DingTalkClient, "post_message", return_value=mock_resp) as mock_post:
        resp = await dingtalk_channel.send("user_123", response)
        assert resp == mock_resp
        mock_post.assert_called_once_with("user_123", response)


@pytest.mark.asyncio
async def test_dingtalk_fault_card_uses_ticket_title(dingtalk_channel):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"success": True}
    mock_resp.status_code = 200

    response = UnifiedResponse(
        response_type=ResponseType.TASK_CARD,
        title="🛠️ VDI 工单通知",
        content="工单ID: fault-1",
        level="info",
        buttons=[],
    )

    with patch.object(DingTalkClient, "get_token", return_value="mock_token"):
        with patch("httpx.AsyncClient.post", return_value=mock_resp) as mock_post:
            await dingtalk_channel.client.post_message("user_123", response)
            payload = mock_post.call_args.kwargs["json"]
            msg_param = json.loads(payload["msgParam"])
            assert msg_param["title"] == "🛠️ VDI 工单通知"
            assert "### 🛠️ VDI 工单通知" in msg_param["text"]
            assert msg_param["btns"] == []
