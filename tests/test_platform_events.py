import asyncio
import importlib
import sys
import types
from enum import Enum

import pytest

from vdiagent.platform_events import (
    PlatformEventListener,
    build_socketio_connect_config,
    create_socketio_client,
    normalize_platform_event,
)


class AwaitRecorder:
    def __init__(self):
        self.await_count = 0
        self.await_args = None

    async def __call__(self, *args, **kwargs):
        self.await_count += 1
        self.await_args = types.SimpleNamespace(args=args, kwargs=kwargs)

    def assert_not_awaited(self):
        assert self.await_count == 0


def _install_fake_socketio_namespace_module(monkeypatch):
    socketio_mod = types.ModuleType("socketio")

    class FakeAsyncClientNamespace:
        def __init__(self, namespace=None):
            self.namespace = namespace

        async def trigger_event(self, event, *args):
            handler = getattr(self, f"on_{event}", None)
            if handler is None:
                return None
            return await handler(*args)

    socketio_mod.AsyncClientNamespace = FakeAsyncClientNamespace
    monkeypatch.setitem(sys.modules, "socketio", socketio_mod)


def test_build_socketio_connect_config_uses_root_namespace_and_headers(monkeypatch):
    monkeypatch.setenv("VDI_TLS_VERIFY", "true")

    config = build_socketio_connect_config(
        "wss://platform.example/websocket/?EIO=3&transport=websocket",
        "secret-token",
    )

    assert config["connect_url"] == "wss://platform.example"
    assert config["socketio_path"] == "websocket"
    assert config["namespaces"] == ["/"]
    assert config["headers"] == {"Authorization": "Bearer secret-token"}
    assert config["ssl_verify"] is True


def test_build_socketio_connect_config_disables_tls_verification_from_env(monkeypatch):
    monkeypatch.setenv("VDI_TLS_VERIFY", "false")

    config = build_socketio_connect_config(
        "wss://platform.example/websocket/?EIO=3&transport=websocket",
        None,
    )

    assert config["ssl_verify"] is False


def test_create_socketio_client_sets_reconnection_and_tls(monkeypatch):
    captured = {}

    class FakeAsyncClient:
        def __init__(self, **kwargs):
            captured["kwargs"] = kwargs

    socketio_mod = types.ModuleType("socketio")
    socketio_mod.AsyncClient = FakeAsyncClient
    monkeypatch.setitem(sys.modules, "socketio", socketio_mod)

    client = create_socketio_client(ssl_verify=False)

    assert isinstance(client, FakeAsyncClient)
    assert captured["kwargs"]["reconnection"] is True
    assert captured["kwargs"]["ssl_verify"] is False


def test_normalize_platform_event_preserves_task_fields():
    raw = {"type": "task.status", "task_id": "task-123", "status": "running"}

    normalized = normalize_platform_event(raw)

    assert normalized["event_type"] == "task.status"
    assert normalized["task_id"] == "task-123"
    assert normalized["status"] == "running"


def test_normalize_platform_event_tolerates_alert_payload():
    raw = {"message": "Host node is degraded", "severity": "warning"}

    normalized = normalize_platform_event(raw)

    assert normalized["event_type"] == "alert"
    assert normalized["message"] == "Host node is degraded"
    assert normalized["severity"] == "warning"


def test_normalize_platform_event_parses_json_payload():
    normalized = normalize_platform_event('{"type": "task.status", "task_id": "task-9", "status": "done"}')

    assert normalized["event_type"] == "task.status"
    assert normalized["task_id"] == "task-9"
    assert normalized["status"] == "done"


class FakeSocketIOClient:
    def __init__(self):
        self.namespace_handler = None
        self.connect_calls = []
        self.disconnect_calls = 0
        self.emit_calls = []

    def register_namespace(self, namespace_handler):
        import socketio

        if not isinstance(namespace_handler, socketio.AsyncClientNamespace):
            raise TypeError("Not a namespace instance")
        self.namespace_handler = namespace_handler

    async def connect(self, url, headers=None, namespaces=None, socketio_path=None, transports=None):
        self.connect_calls.append(
            {
                "url": url,
                "headers": headers,
                "namespaces": namespaces,
                "socketio_path": socketio_path,
                "transports": transports,
            }
        )

    async def disconnect(self):
        self.disconnect_calls += 1

    async def emit(self, event, data=None, namespace=None):
        self.emit_calls.append(
            {
                "event": event,
                "data": data,
                "namespace": namespace,
            }
        )


def test_platform_event_listener_connects_root_namespace_and_joins_front_room(monkeypatch):
    _install_fake_socketio_namespace_module(monkeypatch)
    client = FakeSocketIOClient()
    listener = PlatformEventListener(
        url="wss://platform.example/websocket/?EIO=3&transport=websocket",
        auth_token="secret",
        client_factory=lambda ssl_verify: client,
    )

    asyncio.run(listener.start())

    assert client.connect_calls == [
        {
            "url": "wss://platform.example",
            "headers": {"Authorization": "Bearer secret"},
            "namespaces": ["/"],
            "socketio_path": "websocket",
            "transports": ["websocket"],
        }
    ]
    assert client.namespace_handler is not None
    assert client.namespace_handler.namespace == "/"
    assert client.emit_calls == [
        {
            "event": "join",
            "data": "FRONT_ROOM",
            "namespace": "/",
        }
    ]

    asyncio.run(listener.stop())
    assert client.disconnect_calls == 1


def test_platform_event_listener_routes_root_namespace_messages(monkeypatch):
    _install_fake_socketio_namespace_module(monkeypatch)
    client = FakeSocketIOClient()
    events = []
    listener = PlatformEventListener(
        url="wss://platform.example/websocket/?EIO=3&transport=websocket",
        auth_token=None,
        client_factory=lambda ssl_verify: client,
    )

    async def handle_event(event):
        events.append(event)

    listener._event_handler = handle_event

    async def run_test():
        await listener.start()
        await client.namespace_handler.trigger_event(
            "message",
            {"type": "task.status", "task_id": "task-42", "status": "running"},
        )
        await listener.stop()

    asyncio.run(run_test())

    assert events == [{"event_type": "task.status", "task_id": "task-42", "status": "running"}]


def test_platform_event_listener_routes_unknown_root_namespace_events(monkeypatch):
    _install_fake_socketio_namespace_module(monkeypatch)
    client = FakeSocketIOClient()
    events = []
    listener = PlatformEventListener(
        url="wss://platform.example/websocket/?EIO=3&transport=websocket",
        auth_token=None,
        client_factory=lambda ssl_verify: client,
    )

    async def handle_event(event):
        events.append(event)

    listener._event_handler = handle_event

    async def run_test():
        await listener.start()
        await client.namespace_handler.trigger_event(
            "approvalUpdate",
            {"task_id": "task-99", "status": "approved"},
        )
        await listener.stop()

    asyncio.run(run_test())

    assert events == [
        {
            "event_type": "task.status",
            "event_name": "approvalUpdate",
            "task_id": "task-99",
            "status": "approved",
        }
    ]
def _load_agent_service_module(monkeypatch):
    langchain_core = types.ModuleType("langchain_core")
    messages_mod = types.ModuleType("langchain_core.messages")

    class AIMessage:
        def __init__(self, content=None, tool_calls=None):
            self.content = content
            self.tool_calls = tool_calls or []

    class HumanMessage:
        def __init__(self, content=None):
            self.content = content

    class ToolMessage:
        def __init__(self, content=None, tool_call_id=None):
            self.content = content
            self.tool_call_id = tool_call_id

    messages_mod.AIMessage = AIMessage
    messages_mod.HumanMessage = HumanMessage
    messages_mod.ToolMessage = ToolMessage
    langchain_core.messages = messages_mod
    monkeypatch.setitem(sys.modules, "langchain_core", langchain_core)
    monkeypatch.setitem(sys.modules, "langchain_core.messages", messages_mod)

    agent_mod = types.ModuleType("vdiagent.agent")
    agent_mod.create_vdi_graph = lambda: "graph"
    monkeypatch.setitem(sys.modules, "vdiagent.agent", agent_mod)

    gateway_mod = types.ModuleType("vdiagent.gateway")

    class DummyGateway:
        async def send_response(self, *args, **kwargs):
            return None

    gateway_mod.gateway = DummyGateway()
    monkeypatch.setitem(sys.modules, "vdiagent.gateway", gateway_mod)

    transcription_mod = types.ModuleType("vdiagent.transcription")
    transcription_mod.transcribe_audio = lambda audio: "transcribed"
    monkeypatch.setitem(sys.modules, "vdiagent.transcription", transcription_mod)

    i18n_mod = types.ModuleType("vdiagent.i18n")
    i18n_mod.get_i18n_text = lambda key: key
    monkeypatch.setitem(sys.modules, "vdiagent.i18n", i18n_mod)

    models_mod = types.ModuleType("vdiagent.models")

    class PlatformType(Enum):
        WEB = "web"
        LARK = "lark"
        DINGTALK = "dingtalk"
        WECOM = "wecom"

    class IMEventType(Enum):
        MESSAGE = "message"
        CALLBACK = "callback"

    class ResponseType(Enum):
        TEXT = "text"
        APPROVAL_CARD = "approval_card"
        TASK_CARD = "task_card"
        ALERT_CARD = "alert_card"

    class UnifiedResponse:
        def __init__(
            self,
            response_type=None,
            content=None,
            message_id=None,
            title=None,
            thread_id=None,
            buttons=None,
            level=None,
            target_id=None,
        ):
            self.response_type = response_type
            self.content = content
            self.message_id = message_id
            self.title = title
            self.thread_id = thread_id
            self.buttons = buttons
            self.level = level
            self.target_id = target_id

    models_mod.UnifiedEvent = object
    models_mod.PlatformType = PlatformType
    models_mod.IMEventType = IMEventType
    models_mod.UnifiedResponse = UnifiedResponse
    models_mod.ResponseType = ResponseType
    monkeypatch.setitem(sys.modules, "vdiagent.models", models_mod)

    sys.modules.pop("vdiagent.agent_service", None)
    return importlib.import_module("vdiagent.agent_service")


def _build_agent_service(monkeypatch):
    agent_service_mod = _load_agent_service_module(monkeypatch)
    service = agent_service_mod.AgentService.__new__(agent_service_mod.AgentService)
    service._task_context_by_id = {}
    return agent_service_mod, service


def test_run_agent_registers_task_context_when_graph_state_contains_task_id(monkeypatch):
    agent_service_mod, service = _build_agent_service(monkeypatch)

    class DummyGraph:
        def __init__(self):
            self._state_calls = 0

        async def astream(self, inputs, config, stream_mode="updates"):
            yield {"action": {"task_id": "task-321"}}

        async def aget_state(self, config):
            self._state_calls += 1
            if self._state_calls == 1:
                return types.SimpleNamespace(next=("wait_for_platform",), values={"task_id": "task-321", "messages": []})
            return types.SimpleNamespace(next=(), values={"messages": []})

    service.graph = DummyGraph()
    send_response = AwaitRecorder()
    monkeypatch.setattr(agent_service_mod.gateway, "send_response", send_response)

    event = types.SimpleNamespace(platform=agent_service_mod.PlatformType.WEB, user_id="user-1", conversation_id="thread-9")
    config = {"configurable": {"thread_id": "web:thread-9", "user_id": "user-1", "platform": "web"}}

    asyncio.run(service._run_agent(event, "launch desktops", config))

    assert service.get_task_context("task-321") == {
        "platform": agent_service_mod.PlatformType.WEB,
        "user_id": "user-1",
        "conversation_id": "thread-9",
    }
    send_response.assert_not_awaited()


def test_task_status_event_routes_to_registered_thread(monkeypatch):
    agent_service_mod, service = _build_agent_service(monkeypatch)
    captured = {}

    async def fake_aupdate_state(config, values, as_node=None):
        captured["config"] = config
        captured["values"] = values
        captured["as_node"] = as_node

    service.graph = types.SimpleNamespace(aupdate_state=fake_aupdate_state)
    send_response = AwaitRecorder()
    monkeypatch.setattr(agent_service_mod.gateway, "send_response", send_response)

    service.register_task_context("task-123", agent_service_mod.PlatformType.WEB, "user-1", "thread-7")

    handled = asyncio.run(
        service.handle_platform_event({"event_type": "task.status", "task_id": "task-123", "status": "running"})
    )

    assert handled is True
    assert captured["config"]["configurable"] == {
        "thread_id": "web:thread-7",
        "user_id": "user-1",
        "platform": "web",
    }
    assert captured["as_node"] == "wait_for_platform"
    assert captured["values"]["task_id"] == "task-123"
    assert captured["values"]["messages"][-1].content == "Task task-123 status: running"
    assert send_response.await_args.args[0] == "user-1"
    assert send_response.await_args.args[1] == agent_service_mod.PlatformType.WEB
    assert send_response.await_args.args[2].content == "Task task-123 status: running"
    assert send_response.await_args.kwargs["conversation_id"] == "thread-7"


def test_task_status_event_clears_mapping_on_terminal_status(monkeypatch):
    agent_service_mod, service = _build_agent_service(monkeypatch)
    captured = {}

    async def fake_aupdate_state(config, values, as_node=None):
        captured["values"] = values

    service.graph = types.SimpleNamespace(aupdate_state=fake_aupdate_state)
    monkeypatch.setattr(agent_service_mod.gateway, "send_response", AwaitRecorder())

    service.register_task_context("task-123", agent_service_mod.PlatformType.WEB, "user-1", "thread-7")

    handled = asyncio.run(service.handle_platform_event({"task_id": "task-123", "status": "completed"}))

    assert handled is True
    assert captured["values"]["task_id"] is None
    assert service.get_task_context("task-123") is None


def test_approval_resume_registers_task_context_and_routes_follow_up_status(monkeypatch):
    agent_service_mod, service = _build_agent_service(monkeypatch)
    sent_responses = AwaitRecorder()
    route_updates = []

    class DummyGraph:
        def __init__(self):
            self.state_calls = 0

        async def aupdate_state(self, config, values, as_node=None):
            route_updates.append((config, values, as_node))

        async def astream(self, inputs, config, stream_mode="updates"):
            yield {"action": {"task_id": "task-555"}}

        async def aget_state(self, config):
            self.state_calls += 1
            return types.SimpleNamespace(next=("wait_for_platform",), values={"task_id": "task-555", "messages": []})

    service.graph = DummyGraph()
    monkeypatch.setattr(agent_service_mod.gateway, "send_response", sent_responses)

    callback_event = types.SimpleNamespace(
        platform=agent_service_mod.PlatformType.WEB,
        user_id="user-9",
        conversation_id="thread-12",
        callback_key="approve",
        message_id=None,
    )
    config = {"configurable": {"thread_id": "web:thread-12", "user_id": "user-9", "platform": "web"}}

    asyncio.run(service._handle_callback(callback_event, config))

    assert service.get_task_context("task-555") == {
        "platform": agent_service_mod.PlatformType.WEB,
        "user_id": "user-9",
        "conversation_id": "thread-12",
    }

    handled = asyncio.run(
        service.handle_platform_event({"event_type": "task.status", "task_id": "task-555", "status": "running"})
    )

    assert handled is True
    assert route_updates[-1][0]["configurable"] == {
        "thread_id": "web:thread-12",
        "user_id": "user-9",
        "platform": "web",
    }
    assert route_updates[-1][1]["messages"][-1].content == "Task task-555 status: running"
    assert sent_responses.await_count == 2
    assert sent_responses.await_args.kwargs["conversation_id"] == "thread-12"
    assert sent_responses.await_args.args[2].content == "Task task-555 status: running"


def test_notify_alert_event_routes_to_im_only(monkeypatch):
    agent_service_mod, service = _build_agent_service(monkeypatch)
    sent = []

    async def fake_send_response(user_id, platform, response, conversation_id=None):
        sent.append((user_id, platform, response, conversation_id))

    def fake_get_channel(platform):
        if platform in {agent_service_mod.PlatformType.LARK, agent_service_mod.PlatformType.WECOM}:
            return object()
        raise ValueError("not configured")

    monkeypatch.setattr(agent_service_mod.gateway, "send_response", fake_send_response)
    monkeypatch.setattr(agent_service_mod.gateway, "get_channel", fake_get_channel, raising=False)
    monkeypatch.setenv("ADMIN_IM_USER_ID", "admin-1")

    handled = asyncio.run(
        service.handle_platform_event(
            {
                "event_name": "notify",
                "result": {
                    "event": "monitor.alarm.event",
                    "messageId": "msg-1",
                    "createTime": "2026-04-17 17:36:10",
                    "payload": {
                        "departAdminUserIds": ["all"],
                        "eventsData": {
                            "H": {"num": 1, "detail": None},
                            "L": {"num": 0, "detail": None},
                        },
                        "regionId": "all",
                        "zoneId": "all",
                    },
                },
                "user_id": "all",
            }
        )
    )

    assert handled is True
    assert [item[1] for item in sent] == [
        agent_service_mod.PlatformType.LARK,
        agent_service_mod.PlatformType.WECOM,
    ]
    assert all(item[0] == "admin-1" for item in sent)
    assert all(item[2].response_type == agent_service_mod.ResponseType.ALERT_CARD for item in sent)
    assert "monitor.alarm.event" in sent[0][2].content
    assert "严重: 1" in sent[0][2].content


def test_notify_workflow_event_routes_task_card_with_buttons(monkeypatch):
    agent_service_mod, service = _build_agent_service(monkeypatch)
    sent = []

    async def fake_send_response(user_id, platform, response, conversation_id=None):
        sent.append((user_id, platform, response, conversation_id))

    monkeypatch.setattr(agent_service_mod.gateway, "send_response", fake_send_response)
    monkeypatch.setattr(agent_service_mod.gateway, "get_channel", lambda platform: object(), raising=False)
    monkeypatch.setenv("ADMIN_IM_USER_ID", "admin-1")

    handled = asyncio.run(
        service.handle_platform_event(
            {
                "event_name": "notify",
                "result": {
                    "event": "vdi.workflow.create",
                    "createTime": "2026-04-17 17:36:23",
                    "payload": {
                        "resources": [
                            {
                                "resourceId": "workflow-1",
                                "resourceName": "磁盘扩容",
                                "resourceType": "approval",
                            }
                        ]
                    },
                },
                "user_id": "all",
            }
        )
    )

    assert handled is True
    assert sent
    response = sent[0][2]
    assert response.response_type == agent_service_mod.ResponseType.TASK_CARD
    assert response.buttons == [
        {"title": "im_btn_approve", "key": "platform_workflow:approval:workflow-1"},
        {"title": "im_btn_reject", "key": "platform_workflow:reject:workflow-1"},
    ]


def test_notify_fault_event_routes_task_card_without_buttons(monkeypatch):
    agent_service_mod, service = _build_agent_service(monkeypatch)
    sent = []

    async def fake_send_response(user_id, platform, response, conversation_id=None):
        sent.append((user_id, platform, response, conversation_id))

    monkeypatch.setattr(agent_service_mod.gateway, "send_response", fake_send_response)
    monkeypatch.setattr(agent_service_mod.gateway, "get_channel", lambda platform: object(), raising=False)
    monkeypatch.setenv("ADMIN_IM_USER_ID", "admin-1")

    handled = asyncio.run(
        service.handle_platform_event(
            {
                "event_name": "notify",
                "result": {
                    "createTime": "2026-05-08 15:09:46",
                    "event": "vdi.fault.create",
                    "messageId": "cb81fa1999c04f8a90d4a2852fe214d4",
                    "payload": {
                        "resources": [
                            {
                                "resourceId": "0b6dd55918ca4817a52ec134d9dcd7ea",
                                "resourceName": "桌面问题",
                                "resourceType": "fault",
                                "result": "success",
                            }
                        ],
                    },
                    "taskId": "4968f6ff595e4f7f97c3e3778a03145f",
                },
                "user_id": "all",
            }
        )
    )

    assert handled is True
    assert sent
    response = sent[0][2]
    assert response.response_type == agent_service_mod.ResponseType.TASK_CARD
    assert response.title == "🛠️ VDI 工单通知"
    assert response.level == "info"
    assert response.buttons == []
    assert "vdi.fault.create" in response.content
    assert "桌面问题" in response.content
    assert "4968f6ff595e4f7f97c3e3778a03145f" in response.content


def test_platform_workflow_callback_calls_handle_workflow(monkeypatch):
    agent_service_mod, service = _build_agent_service(monkeypatch)
    send_response = AwaitRecorder()
    calls = []

    class FakeVDIClient:
        async def handle_workflow(self, workflow_ids, status, description):
            calls.append((workflow_ids, status, description))
            return {"result": "success"}

    monkeypatch.setattr(agent_service_mod.gateway, "send_response", send_response)
    monkeypatch.setattr(agent_service_mod, "get_vdi_client", lambda: FakeVDIClient(), raising=False)

    callback_event = types.SimpleNamespace(
        platform=agent_service_mod.PlatformType.LARK,
        user_id="admin-1",
        conversation_id="chat-1",
        callback_key="platform_workflow:approval:workflow-1",
        message_id=None,
    )
    config = {"configurable": {"thread_id": "lark:chat-1", "user_id": "admin-1", "platform": "lark"}}

    asyncio.run(service._handle_callback(callback_event, config))

    assert calls == [
        (["workflow-1"], "approval", "Approved via IM card")
    ]
    assert send_response.await_args.args[0] == "admin-1"
    assert send_response.await_args.args[1] == agent_service_mod.PlatformType.LARK
    assert "workflow-1" in send_response.await_args.args[2].content


def test_rejected_approval_builds_tool_messages_for_pending_tool_calls(monkeypatch):
    agent_service_mod, service = _build_agent_service(monkeypatch)

    class DummyGraph:
        async def aget_state(self, config):
            return types.SimpleNamespace(
                values={
                    "messages": [
                        agent_service_mod.AIMessage(
                            content="Need approval",
                            tool_calls=[
                                {
                                    "name": "reboot_desktop",
                                    "args": {"desktop_id": "vm-1"},
                                    "id": "call-1",
                                }
                            ],
                        )
                    ]
                }
            )

    service.graph = DummyGraph()

    messages = asyncio.run(service._build_rejected_tool_messages({"configurable": {"thread_id": "lark:chat-1"}}))

    assert len(messages) == 1
    assert isinstance(messages[0], agent_service_mod.ToolMessage)
    assert messages[0].tool_call_id == "call-1"
    assert messages[0].content == "Operation rejected by administrator."


def _load_server_module(monkeypatch):
    fastapi = types.ModuleType("fastapi")

    class DummyFastAPI:
        def __init__(self):
            self.state = types.SimpleNamespace()

        def on_event(self, name):
            def decorator(func):
                return func

            return decorator

        def get(self, path):
            def decorator(func):
                return func

            return decorator

        post = patch = delete = websocket = get

        def add_middleware(self, *args, **kwargs):
            return None

        def mount(self, *args, **kwargs):
            return None

    class DummyHTTPException(Exception):
        def __init__(self, status_code=None, detail=None):
            super().__init__(detail)
            self.status_code = status_code
            self.detail = detail

    fastapi.FastAPI = DummyFastAPI
    fastapi.Request = object
    fastapi.HTTPException = DummyHTTPException
    fastapi.Security = lambda dependency=None: dependency
    fastapi.Depends = lambda dependency=None: dependency
    fastapi.WebSocket = object
    fastapi.WebSocketDisconnect = Exception
    fastapi.BackgroundTasks = object
    monkeypatch.setitem(sys.modules, "fastapi", fastapi)

    pydantic = types.ModuleType("pydantic")
    pydantic.BaseModel = type("BaseModel", (), {})
    monkeypatch.setitem(sys.modules, "pydantic", pydantic)

    agent_mod = types.ModuleType("vdiagent.agent")
    agent_mod.create_vdi_graph = lambda: "graph"
    monkeypatch.setitem(sys.modules, "vdiagent.agent", agent_mod)

    gateway_mod = types.ModuleType("vdiagent.gateway")

    class DummyGateway:
        def register_channel(self, platform, channel):
            return None

        def get_channel(self, platform):
            return object()

        async def send_response(self, **kwargs):
            return None

    gateway_mod.gateway = DummyGateway()
    monkeypatch.setitem(sys.modules, "vdiagent.gateway", gateway_mod)

    channels = {
        "vdiagent.channels.wecom": "WeComChannel",
        "vdiagent.channels.dingtalk": "DingTalkChannel",
        "vdiagent.channels.lark": "LarkChannel",
        "vdiagent.channels.web": "WebChannel",
    }
    for module_name, class_name in channels.items():
        module = types.ModuleType(module_name)
        setattr(module, class_name, type(class_name, (), {}))
        monkeypatch.setitem(sys.modules, module_name, module)

    agent_service_mod = types.ModuleType("vdiagent.agent_service")

    async def handle_platform_event(event):
        return False

    agent_service_mod.agent_service = types.SimpleNamespace(
        graph="graph",
        reset_graph=lambda: "graph",
        process_event=lambda event: None,
        handle_platform_event=handle_platform_event,
    )
    agent_service_mod.build_agent_thread_id = lambda platform, thread_id: "%s:%s" % (platform.value, thread_id)
    monkeypatch.setitem(sys.modules, "vdiagent.agent_service", agent_service_mod)

    tools_mod = types.ModuleType("vdiagent.tools")
    tools_mod.inspect_system = types.SimpleNamespace(ainvoke=lambda payload: "ok")
    monkeypatch.setitem(sys.modules, "vdiagent.tools", tools_mod)

    auth_mod = types.ModuleType("vdiagent.auth")
    auth_mod.verify_jwt = lambda: {"user_id": "test"}
    auth_mod.get_user_id_from_token = lambda token: "test"
    monkeypatch.setitem(sys.modules, "vdiagent.auth", auth_mod)

    i18n_mod = types.ModuleType("vdiagent.i18n")
    i18n_mod.get_all_translations = lambda lang=None: {}
    monkeypatch.setitem(sys.modules, "vdiagent.i18n", i18n_mod)

    models_mod = types.ModuleType("vdiagent.models")

    class PlatformType(Enum):
        WEB = "web"
        LARK = "lark"
        DINGTALK = "dingtalk"
        WECOM = "wecom"

    class ResponseType(Enum):
        MARKDOWN = "markdown"

    class UnifiedResponse:
        def __init__(self, response_type=None, content=None):
            self.response_type = response_type
            self.content = content

    models_mod.UnifiedEvent = object
    models_mod.PlatformType = PlatformType
    models_mod.IMEventType = object
    models_mod.UnifiedResponse = UnifiedResponse
    models_mod.ResponseType = ResponseType
    models_mod.AlertPayload = object
    monkeypatch.setitem(sys.modules, "vdiagent.models", models_mod)

    persistence_mod = types.ModuleType("vdiagent.persistence")
    persistence_mod.get_user_sessions = lambda user_id: []
    persistence_mod.create_session = lambda thread_id, user_id: None
    persistence_mod.init_session_table = lambda: None
    persistence_mod.get_session = lambda thread_id: {"user_id": "test"}
    persistence_mod.set_session_title_if_empty = lambda thread_id, title: None
    persistence_mod.update_session_title = lambda thread_id, title: None
    persistence_mod.update_session_activity = lambda thread_id, preview=None: None
    persistence_mod.delete_session = lambda thread_id: None

    async def delete_checkpoint_thread_state(thread_id):
        return {"status": "missing", "strategy": None}

    async def init_checkpointer():
        return None

    async def close_checkpointer():
        return None

    persistence_mod.delete_checkpoint_thread_state = delete_checkpoint_thread_state
    persistence_mod.init_checkpointer = init_checkpointer
    persistence_mod.close_checkpointer = close_checkpointer
    monkeypatch.setitem(sys.modules, "vdiagent.persistence", persistence_mod)

    apscheduler_mod = types.ModuleType("apscheduler")
    monkeypatch.setitem(sys.modules, "apscheduler", apscheduler_mod)
    apscheduler_schedulers_mod = types.ModuleType("apscheduler.schedulers")
    monkeypatch.setitem(sys.modules, "apscheduler.schedulers", apscheduler_schedulers_mod)
    apscheduler_asyncio_mod = types.ModuleType("apscheduler.schedulers.asyncio")

    class AsyncIOScheduler:
        def add_job(self, *args, **kwargs):
            return None

        def start(self):
            return None

        def shutdown(self):
            return None

    apscheduler_asyncio_mod.AsyncIOScheduler = AsyncIOScheduler
    monkeypatch.setitem(sys.modules, "apscheduler.schedulers.asyncio", apscheduler_asyncio_mod)

    instrumentator_mod = types.ModuleType("prometheus_fastapi_instrumentator")

    class Instrumentator:
        def instrument(self, app):
            return self

        def expose(self, app):
            return self

    instrumentator_mod.Instrumentator = Instrumentator
    monkeypatch.setitem(sys.modules, "prometheus_fastapi_instrumentator", instrumentator_mod)

    prometheus_client_mod = types.ModuleType("prometheus_client")

    class Counter:
        def __init__(self, *args, **kwargs):
            return None

    prometheus_client_mod.Counter = Counter
    monkeypatch.setitem(sys.modules, "prometheus_client", prometheus_client_mod)

    staticfiles_mod = types.ModuleType("fastapi.staticfiles")
    staticfiles_mod.StaticFiles = type("StaticFiles", (), {"__init__": lambda self, *args, **kwargs: None})
    monkeypatch.setitem(sys.modules, "fastapi.staticfiles", staticfiles_mod)

    responses_mod = types.ModuleType("fastapi.responses")
    responses_mod.FileResponse = lambda path: path
    monkeypatch.setitem(sys.modules, "fastapi.responses", responses_mod)

    cors_mod = types.ModuleType("fastapi.middleware.cors")
    cors_mod.CORSMiddleware = object
    monkeypatch.setitem(sys.modules, "fastapi.middleware.cors", cors_mod)

    sys.modules.pop("vdiagent.server", None)
    return importlib.import_module("vdiagent.server")


def test_startup_and_shutdown_manage_platform_listener(monkeypatch):
    server = _load_server_module(monkeypatch)
    calls = []

    class DummyChannel:
        async def start_listening(self, dispatch_event):
            calls.append("web_channel_started")

    class DummyListener:
        async def start(self):
            calls.append("listener_started")

        async def stop(self):
            calls.append("listener_stopped")

    monkeypatch.setenv("VDI_WS_URL", "wss://platform.example/ws")
    monkeypatch.delenv("VDI_BASE_URL", raising=False)
    monkeypatch.delenv("VDI_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("VDI_HTTP_TIMEOUT", raising=False)
    monkeypatch.delenv("VDI_TLS_VERIFY", raising=False)
    real_factory = server.create_platform_event_listener
    monkeypatch.setattr(server, "init_session_table", lambda: calls.append("session_table"))

    async def fake_init_checkpointer():
        calls.append("checkpointer_started")

    async def fake_close_checkpointer():
        calls.append("checkpointer_stopped")

    monkeypatch.setattr(server, "init_checkpointer", fake_init_checkpointer)
    monkeypatch.setattr(server, "close_checkpointer", fake_close_checkpointer)
    monkeypatch.setattr(server.agent_service, "reset_graph", lambda: "graph")
    monkeypatch.setattr(server.gateway, "register_channel", lambda platform, channel: calls.append(("register", platform.value)))
    monkeypatch.setattr(server, "WebChannel", DummyChannel)
    monkeypatch.setattr(server, "LarkChannel", lambda config: None)
    monkeypatch.setattr(server, "DingTalkChannel", lambda config: None)
    monkeypatch.setattr(server, "WeComChannel", lambda config: None)
    monkeypatch.setattr(server, "create_platform_event_listener", lambda: DummyListener())
    monkeypatch.setattr(server.scheduler, "add_job", lambda *args, **kwargs: calls.append("job_added"))
    monkeypatch.setattr(server.scheduler, "start", lambda: calls.append("scheduler_started"))
    monkeypatch.setattr(server.scheduler, "shutdown", lambda: calls.append("scheduler_stopped"))
    monkeypatch.setattr(server.app.state, "platform_event_listener", None, raising=False)

    asyncio.run(server.startup_event())
    asyncio.run(server.stop_scheduler())

    assert "listener_started" in calls
    assert "listener_stopped" in calls
    assert server.app.state.platform_event_listener is None
    listener = real_factory()
    assert isinstance(listener, server.PlatformEventListener)
    assert listener.url == "wss://platform.example/ws"
    assert listener.auth_token is None


def test_startup_continues_when_platform_listener_creation_fails(monkeypatch):
    server = _load_server_module(monkeypatch)
    calls = []

    class DummyChannel:
        async def start_listening(self, dispatch_event):
            calls.append("web_channel_started")

    monkeypatch.setenv("VDI_WS_URL", "wss://platform.example/ws")
    monkeypatch.setenv("VDI_AUTH_TOKEN", "secret")
    monkeypatch.setattr(server, "init_session_table", lambda: calls.append("session_table"))

    async def fake_init_checkpointer():
        calls.append("checkpointer_started")

    async def fake_close_checkpointer():
        calls.append("checkpointer_stopped")

    monkeypatch.setattr(server, "init_checkpointer", fake_init_checkpointer)
    monkeypatch.setattr(server, "close_checkpointer", fake_close_checkpointer)
    monkeypatch.setattr(server.agent_service, "reset_graph", lambda: "graph")
    monkeypatch.setattr(server.gateway, "register_channel", lambda platform, channel: calls.append(("register", platform.value)))
    monkeypatch.setattr(server, "WebChannel", DummyChannel)
    monkeypatch.setattr(server, "LarkChannel", lambda config: None)
    monkeypatch.setattr(server, "DingTalkChannel", lambda config: None)
    monkeypatch.setattr(server, "WeComChannel", lambda config: None)
    monkeypatch.setattr(server, "create_platform_event_listener", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    monkeypatch.setattr(server.scheduler, "add_job", lambda *args, **kwargs: calls.append("job_added"))
    monkeypatch.setattr(server.scheduler, "start", lambda: calls.append("scheduler_started"))
    monkeypatch.setattr(server.scheduler, "shutdown", lambda: calls.append("scheduler_stopped"))
    monkeypatch.setattr(server.app.state, "platform_event_listener", None, raising=False)

    asyncio.run(server.startup_event())
    asyncio.run(server.stop_scheduler())

    assert "scheduler_started" in calls
    assert "checkpointer_stopped" in calls
    assert server.app.state.platform_event_listener is None


def test_startup_skips_platform_listener_when_disabled(monkeypatch):
    server = _load_server_module(monkeypatch)
    calls = []

    class DummyChannel:
        async def start_listening(self, dispatch_event):
            calls.append("web_channel_started")

    monkeypatch.delenv("VDI_WS_URL", raising=False)
    monkeypatch.setenv("VDI_AUTH_TOKEN", "secret")
    monkeypatch.setattr(server, "init_session_table", lambda: calls.append("session_table"))

    async def fake_init_checkpointer():
        calls.append("checkpointer_started")

    async def fake_close_checkpointer():
        calls.append("checkpointer_stopped")

    monkeypatch.setattr(server, "init_checkpointer", fake_init_checkpointer)
    monkeypatch.setattr(server, "close_checkpointer", fake_close_checkpointer)
    monkeypatch.setattr(server.agent_service, "reset_graph", lambda: "graph")
    monkeypatch.setattr(server.gateway, "register_channel", lambda platform, channel: calls.append(("register", platform.value)))
    monkeypatch.setattr(server, "WebChannel", DummyChannel)
    monkeypatch.setattr(server, "LarkChannel", lambda config: None)
    monkeypatch.setattr(server, "DingTalkChannel", lambda config: None)
    monkeypatch.setattr(server, "WeComChannel", lambda config: None)
    monkeypatch.setattr(server.scheduler, "add_job", lambda *args, **kwargs: calls.append("job_added"))
    monkeypatch.setattr(server.scheduler, "start", lambda: calls.append("scheduler_started"))
    monkeypatch.setattr(server.scheduler, "shutdown", lambda: calls.append("scheduler_stopped"))
    monkeypatch.setattr(server.app.state, "platform_event_listener", None, raising=False)

    asyncio.run(server.startup_event())
    asyncio.run(server.stop_scheduler())

    assert server.app.state.platform_event_listener is None
    assert server.create_platform_event_listener() is None


def test_validate_vdi_integration_config_allows_websocket_only_mode(monkeypatch):
    server = _load_server_module(monkeypatch)

    monkeypatch.delenv("VDI_BASE_URL", raising=False)
    monkeypatch.delenv("VDI_HTTP_TIMEOUT", raising=False)
    monkeypatch.delenv("VDI_TLS_VERIFY", raising=False)
    monkeypatch.setenv("VDI_WS_URL", "wss://platform.example/ws")
    monkeypatch.setenv("VDI_AUTH_TOKEN", "secret")

    config = server.validate_vdi_integration_config()

    assert config == {"http_enabled": False, "websocket_enabled": True}


def test_startup_rejects_partial_http_vdi_config(monkeypatch):
    server = _load_server_module(monkeypatch)

    monkeypatch.setenv("VDI_BASE_URL", "https://platform.example")
    monkeypatch.delenv("VDI_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("VDI_WS_URL", raising=False)

    with pytest.raises(RuntimeError, match="VDI_AUTH_TOKEN must be set when VDI_BASE_URL is configured"):
        asyncio.run(server.startup_event())


def test_startup_dispatch_event_uses_main_loop_for_thread_callbacks(monkeypatch):
    server = _load_server_module(monkeypatch)
    calls = {"loop": None, "exceptions": []}

    class DummyChannel:
        async def start_listening(self, dispatch_event):
            import threading

            def invoke():
                try:
                    dispatch_event(types.SimpleNamespace(platform=server.PlatformType.LARK))
                except Exception as exc:
                    calls["exceptions"].append(exc)

            thread = threading.Thread(target=invoke)
            thread.start()
            thread.join()

    async def fake_process_event(event):
        return None

    def fake_run_coroutine_threadsafe(coro, loop):
        calls["loop"] = loop
        coro.close()
        return object()

    monkeypatch.setattr(server, "init_session_table", lambda: None)
    monkeypatch.setattr(server, "init_checkpointer", lambda: asyncio.sleep(0))
    monkeypatch.setattr(server, "close_checkpointer", lambda: asyncio.sleep(0))
    monkeypatch.setattr(server.agent_service, "reset_graph", lambda: "graph")
    monkeypatch.setattr(server.agent_service, "process_event", fake_process_event)
    monkeypatch.setattr(server.gateway, "register_channel", lambda platform, channel: None)
    monkeypatch.setattr(server, "WebChannel", DummyChannel)
    monkeypatch.setattr(server, "LarkChannel", lambda config: None)
    monkeypatch.setattr(server, "DingTalkChannel", lambda config: None)
    monkeypatch.setattr(server, "WeComChannel", lambda config: None)
    monkeypatch.setattr(server.asyncio, "run_coroutine_threadsafe", fake_run_coroutine_threadsafe)
    monkeypatch.setattr(server.scheduler, "add_job", lambda *args, **kwargs: None)
    monkeypatch.setattr(server.scheduler, "start", lambda: None)
    monkeypatch.setattr(server.scheduler, "shutdown", lambda: None)
    monkeypatch.setattr(server.app.state, "platform_event_listener", None, raising=False)
    monkeypatch.delenv("VDI_WS_URL", raising=False)

    asyncio.run(server.startup_event())

    assert calls["exceptions"] == []
    assert calls["loop"] is not None
