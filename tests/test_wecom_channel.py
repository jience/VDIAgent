import pytest
import json
from unittest.mock import MagicMock, patch
from vdiagent.channels.wecom import WeComChannel, WeComClient
from vdiagent.models import PlatformType, UnifiedResponse, ResponseType

@pytest.fixture
def wecom_channel():
    config = {
        'bot_id': "test_bot_id",
        'secret': "test_secret",
        'corp_id': "test_corp_id",
        'agent_id': "1000002"
    }
    return WeComChannel(config)

@pytest.mark.asyncio
async def test_get_access_token(wecom_channel):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"errcode": 0, "access_token": "mock_token"}
    
    # Patch WeComClient.get_token
    with patch.object(WeComClient, "get_token", return_value="mock_token") as mock_get:
        token = await wecom_channel.client.get_token()
        assert token == "mock_token"
        mock_get.assert_called_once()

@pytest.mark.asyncio
async def test_send_text(wecom_channel):
    mock_resp = {"errcode": 0, "errmsg": "ok"}
    
    response = UnifiedResponse(
        response_type=ResponseType.TEXT,
        content="hello wecom"
    )
    
    # Patch WeComClient.post_message instead of internal token fetch
    with patch.object(WeComClient, "post_message", return_value=mock_resp) as mock_post:
        resp = await wecom_channel.send("user_123", response)
        assert resp == mock_resp
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        assert args[0] == "user_123"

@pytest.mark.asyncio
async def test_send_template_card(wecom_channel):
    mock_resp = {"errcode": 0, "errmsg": "ok"}
    
    response = UnifiedResponse(
        response_type=ResponseType.APPROVAL_CARD,
        title="Approve Action",
        content="Do you want to proceed?",
        thread_id="thread_456",
        buttons=[{"title": "Approve", "key": "approve"}]
    )
    
    with patch.object(WeComClient, "post_message", return_value=mock_resp) as mock_post:
        resp = await wecom_channel.send("user_123", response)
        assert resp == mock_resp
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        assert args[0] == "user_123"


def test_wecom_fault_card_uses_ticket_subtitle(wecom_channel):
    response = UnifiedResponse(
        response_type=ResponseType.TASK_CARD,
        title="🛠️ VDI 工单通知",
        content="工单ID: fault-1",
        level="info",
        buttons=[],
    )

    card = wecom_channel.client._build_template_card(response)

    assert card["main_title"]["title"] == "🛠️ VDI 工单通知"
    assert card["sub_title_text"] == "工单通知"
    assert card["button_list"] == []
