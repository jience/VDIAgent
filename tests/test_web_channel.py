import asyncio

from vdiagent.channels.web import WebChannel
from vdiagent.models import UnifiedResponse, ResponseType


class DummyWebSocket:
    def __init__(self, fail=False):
        self.fail = fail
        self.messages = []

    async def send_json(self, payload):
        if self.fail:
            raise RuntimeError("socket closed")
        self.messages.append(payload)


def test_register_ws_supports_multiple_connections_for_same_session():
    channel = WebChannel()
    ws1 = DummyWebSocket()
    ws2 = DummyWebSocket()

    channel.register_ws("thread-1", ws1)
    channel.register_ws("thread-1", ws2)

    response = UnifiedResponse(
        response_type=ResponseType.TEXT,
        content="hello",
        message_id="msg-1",
    )
    result = asyncio.run(channel.send("user-1", response, conversation_id="thread-1"))

    assert result["status"] == "sent"
    assert ws1.messages == [
        {"type": "chunk", "content": "hello", "message_id": "msg-1"},
        {"type": "end", "message_id": "msg-1"},
    ]
    assert ws2.messages == [
        {"type": "chunk", "content": "hello", "message_id": "msg-1"},
        {"type": "end", "message_id": "msg-1"},
    ]


def test_send_cleans_up_failed_websocket_and_keeps_healthy_connections():
    channel = WebChannel()
    failing_ws = DummyWebSocket(fail=True)
    healthy_ws = DummyWebSocket()

    channel.register_ws("thread-1", failing_ws)
    channel.register_ws("thread-1", healthy_ws)

    response = UnifiedResponse(
        response_type=ResponseType.TEXT,
        content="hello",
        message_id="msg-1",
    )
    result = asyncio.run(channel.send("user-1", response, conversation_id="thread-1"))

    assert result["status"] == "sent"
    assert len(channel.active_websockets["thread-1"]) == 1
    assert healthy_ws.messages == [
        {"type": "chunk", "content": "hello", "message_id": "msg-1"},
        {"type": "end", "message_id": "msg-1"},
    ]


def test_unregister_ws_removes_only_the_target_connection():
    channel = WebChannel()
    ws1 = DummyWebSocket()
    ws2 = DummyWebSocket()

    channel.register_ws("thread-1", ws1)
    channel.register_ws("thread-1", ws2)
    channel.unregister_ws("thread-1", ws1)

    assert channel.active_websockets["thread-1"] == [ws2]


def test_send_assigns_message_id_when_missing():
    channel = WebChannel()
    ws = DummyWebSocket()

    channel.register_ws("thread-1", ws)

    response = UnifiedResponse(response_type=ResponseType.TEXT, content="hello")
    result = asyncio.run(channel.send("user-1", response, conversation_id="thread-1"))

    assert result["status"] == "sent"
    assert ws.messages[0]["type"] == "chunk"
    assert ws.messages[1]["type"] == "end"
    assert ws.messages[0]["message_id"]
    assert ws.messages[0]["message_id"] == ws.messages[1]["message_id"]
