import pytest
import json
import base64
import httpx
from unittest.mock import MagicMock, patch
from lark_oapi.ws.const import HEADER_TYPE, HEADER_BIZ_RT
from lark_oapi.ws.enum import FrameType, MessageType
from lark_oapi.ws.pb.pbbp2_pb2 import Frame
from vdiagent.channels.lark import LarkChannel, LarkClient, CardAwareLarkWSClient
from vdiagent.models import PlatformType, UnifiedResponse, ResponseType, UnifiedEvent, IMEventType

@pytest.fixture
def lark_channel():
    config = {
        "app_id": "test_app_id",
        "app_secret": "test_app_secret",
        "verification_token": "test_vtoken",
        "encrypt_key": "test_ekey"
    }
    return LarkChannel(config)


def test_handle_card_action_returns_success_toast(lark_channel):
    received = []
    lark_channel.on_event_received = lambda event: received.append(event)

    data = type(
        "ActionData",
        (),
        {
            "operator": type("Operator", (), {"open_id": "ou_xxx"})(),
            "action": type("Action", (), {"value": {"action": "platform_workflow:approval:workflow-1"}})(),
            "context": type("Context", (), {"open_chat_id": "oc_xxx", "open_message_id": "om_xxx"})(),
        },
    )()

    response = lark_channel._handle_card_action(data)

    assert received
    assert received[0].message_id == "om_xxx"
    assert response == {"toast": {"type": "success", "content": "Action received. Processing."}}


def test_handle_card_action_returns_error_toast_on_dispatch_failure(lark_channel):
    lark_channel.on_event_received = lambda event: (_ for _ in ()).throw(RuntimeError("boom"))

    data = type(
        "ActionData",
        (),
        {
            "operator": type("Operator", (), {"open_id": "ou_xxx"})(),
            "action": type("Action", (), {"value": {"action": "platform_workflow:approval:workflow-1"}})(),
            "context": type("Context", (), {"open_chat_id": "oc_xxx"})(),
        },
    )()

    response = lark_channel._handle_card_action(data)

    assert response == {"toast": {"type": "error", "content": "Action failed."}}


@pytest.mark.asyncio
async def test_card_aware_ws_client_dispatches_card_frame():
    class FakeDispatcher:
        def __init__(self):
            self.payload = None

        def do_without_validation(self, payload):
            self.payload = json.loads(payload.decode("utf-8"))
            return {"toast": {"type": "success", "content": "ok"}}

    sent = []
    client = CardAwareLarkWSClient(
        "app_id",
        "app_secret",
        event_handler=FakeDispatcher(),
    )

    async def fake_write_message(data):
        sent.append(data)

    client._write_message = fake_write_message

    frame = Frame()
    frame.method = FrameType.DATA.value
    frame.SeqID = 1
    frame.LogID = 1
    frame.service = 1
    header = frame.headers.add()
    header.key = HEADER_TYPE
    header.value = MessageType.CARD.value
    frame.payload = json.dumps(
        {
            "schema": "2.0",
            "header": {"event_type": "card.action.trigger"},
            "event": {
                "operator": {"open_id": "ou_xxx"},
                "action": {"value": {"action": "platform_workflow:approval:workflow-1"}},
                "context": {"open_chat_id": "oc_xxx", "open_message_id": "om_xxx"},
            },
        }
    ).encode("utf-8")

    await client._handle_data_frame(frame)

    assert sent
    response_frame = Frame()
    response_frame.ParseFromString(sent[0])
    response = json.loads(response_frame.payload.decode("utf-8"))
    decoded_data = json.loads(base64.b64decode(response["data"]).decode("utf-8"))
    assert response["code"] == 200
    assert decoded_data == {"toast": {"type": "success", "content": "ok"}}
    assert any(header.key == HEADER_BIZ_RT for header in response_frame.headers)


@pytest.mark.asyncio
async def test_card_aware_ws_client_routes_card_frame_to_lark_channel(lark_channel):
    received = []
    sent = []
    lark_channel.on_event_received = lambda event: received.append(event)
    client = CardAwareLarkWSClient(
        "app_id",
        "app_secret",
        event_handler=lark_channel.dispatcher,
    )

    async def fake_write_message(data):
        sent.append(data)

    client._write_message = fake_write_message

    frame = Frame()
    frame.method = FrameType.DATA.value
    frame.SeqID = 1
    frame.LogID = 1
    frame.service = 1
    header = frame.headers.add()
    header.key = HEADER_TYPE
    header.value = MessageType.CARD.value
    frame.payload = json.dumps(
        {
            "schema": "2.0",
            "header": {"event_type": "card.action.trigger"},
            "event": {
                "operator": {"open_id": "ou_xxx"},
                "action": {"value": {"action": "platform_workflow:approval:workflow-1"}},
                "context": {"open_chat_id": "oc_xxx", "open_message_id": "om_xxx"},
            },
        }
    ).encode("utf-8")

    await client._handle_data_frame(frame)

    assert received
    assert received[0].callback_key == "platform_workflow:approval:workflow-1"
    assert received[0].message_id == "om_xxx"
    response_frame = Frame()
    response_frame.ParseFromString(sent[0])
    response = json.loads(response_frame.payload.decode("utf-8"))
    decoded_data = json.loads(base64.b64decode(response["data"]).decode("utf-8"))
    assert decoded_data["toast"]["type"] == "success"

@pytest.mark.asyncio
async def test_lark_client_get_token():
    client = LarkClient("test_app_id", "test_app_secret")
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"code": 0, "tenant_access_token": "mock_token", "expire": 7200}
    mock_resp.status_code = 200
    
    with patch.dict("os.environ", {}, clear=True):
        with patch("httpx.AsyncClient.post", return_value=mock_resp) as mock_post:
            token = await client.get_token()
            assert token == "mock_token"
            mock_post.assert_called_once()
            args, kwargs = mock_post.call_args
            assert kwargs["json"]["app_id"] == "test_app_id"
            assert kwargs["json"]["app_secret"] == "test_app_secret"

@pytest.mark.asyncio
async def test_send_text(lark_channel):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"code": 0, "msg": "ok"}
    mock_resp.status_code = 200
    
    response = UnifiedResponse(
        response_type=ResponseType.TEXT,
        content="hello"
    )
    
    with patch.dict("os.environ", {}, clear=True):
        with patch.object(LarkClient, "get_token", return_value="mock_token"):
            with patch("httpx.AsyncClient.post", return_value=mock_resp) as mock_post:
                resp = await lark_channel.send("user_123", response)
                assert resp == {"code": 0, "msg": "ok"}
                mock_post.assert_called_once()
                args, kwargs = mock_post.call_args
                assert "Authorization" in kwargs["headers"]
                assert kwargs["headers"]["Authorization"] == "Bearer mock_token"
                assert kwargs["json"]["receive_id"] == "user_123"
                assert kwargs["json"]["msg_type"] == "text"
                content = json.loads(kwargs["json"]["content"])
                assert content["text"] == "hello"


@pytest.mark.asyncio
async def test_send_task_card(lark_channel):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"code": 0, "msg": "ok"}
    mock_resp.status_code = 200

    response = UnifiedResponse(
        response_type=ResponseType.TASK_CARD,
        title="审批待处理",
        content="流程ID: workflow-1",
        buttons=[
            {"title": "批准", "key": "platform_workflow:approval:workflow-1"},
            {"title": "驳回", "key": "platform_workflow:reject:workflow-1"},
        ],
    )

    with patch.dict("os.environ", {}, clear=True):
        with patch.object(LarkClient, "get_token", return_value="mock_token"):
            with patch("httpx.AsyncClient.post", return_value=mock_resp) as mock_post:
                resp = await lark_channel.send("user_123", response)
                assert resp == {"code": 0, "msg": "ok"}
                payload = mock_post.call_args.kwargs["json"]
                assert payload["msg_type"] == "interactive"
                card = json.loads(payload["content"])
                assert card["header"]["title"]["content"] == "审批待处理"
                actions = card["elements"][-1]["actions"]
                assert actions[0]["value"]["action"] == "platform_workflow:approval:workflow-1"
                assert actions[1]["value"]["action"] == "platform_workflow:reject:workflow-1"


@pytest.mark.asyncio
async def test_send_fault_card_uses_info_template_without_actions(lark_channel):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"code": 0, "msg": "ok"}
    mock_resp.status_code = 200

    response = UnifiedResponse(
        response_type=ResponseType.TASK_CARD,
        title="🛠️ VDI 工单通知",
        content="工单ID: fault-1",
        level="info",
        buttons=[],
    )

    with patch.dict("os.environ", {}, clear=True):
        with patch.object(LarkClient, "get_token", return_value="mock_token"):
            with patch("httpx.AsyncClient.post", return_value=mock_resp) as mock_post:
                await lark_channel.send("user_123", response)
                card = json.loads(mock_post.call_args.kwargs["json"]["content"])
                assert card["header"]["template"] == "blue"
                assert card["header"]["title"]["content"] == "🛠️ VDI 工单通知"
                assert all(element["tag"] != "action" for element in card["elements"])
