import pytest
import json
from fastapi.testclient import TestClient
from vdiagent.server import app
from vdiagent.auth import create_access_token
from unittest.mock import AsyncMock, patch

client = TestClient(app)

@pytest.fixture
def auth_token():
    return create_access_token(user_id="test_user")

def test_list_sessions_unauthorized():
    response = client.get("/api/v1/sessions")
    assert response.status_code == 401

def test_list_sessions_authorized(auth_token):
    with patch("vdiagent.server.get_user_sessions") as mock_get:
        mock_get.return_value = [{"thread_id": "1", "title": "Test"}]
        response = client.get(
            "/api/v1/sessions", 
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        assert response.status_code == 200
        assert response.json() == [{"thread_id": "1", "title": "Test"}]

def test_create_session(auth_token):
    with patch("vdiagent.server.create_session") as mock_create:
        response = client.post(
            "/api/v1/sessions", 
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        assert response.status_code == 200
        assert "thread_id" in response.json()
        mock_create.assert_called_once()


def test_auto_title_sets_title_once(auth_token):
    with patch("vdiagent.server.ensure_web_session_access") as mock_access, patch("vdiagent.server.set_session_title_if_empty") as mock_set_title:
        response = client.patch(
            "/api/v1/sessions/thread-1/auto-title",
            headers={"Authorization": f"Bearer {auth_token}"},
            json={"title": "First user prompt"},
        )

        assert response.status_code == 200
        assert response.json() == {"thread_id": "thread-1", "title": "First user prompt"}
        mock_access.assert_called_once_with("thread-1", "test_user")
        mock_set_title.assert_called_once_with("thread-1", "First user prompt")


def test_update_session_title_overwrites_existing_title(auth_token):
    with patch("vdiagent.server.ensure_web_session_access") as mock_access, patch("vdiagent.server.persist_session_title") as mock_update_title:
        response = client.patch(
            "/api/v1/sessions/thread-1",
            headers={"Authorization": f"Bearer {auth_token}"},
            json={"title": "Renamed conversation"},
        )

        assert response.status_code == 200
        assert response.json() == {"thread_id": "thread-1", "title": "Renamed conversation"}
        mock_access.assert_called_once_with("thread-1", "test_user")
        mock_update_title.assert_called_once_with("thread-1", "Renamed conversation")


def test_delete_session_removes_thread_state_and_record(auth_token):
    with patch("vdiagent.server.ensure_web_session_access") as mock_access, patch("vdiagent.server.delete_web_thread_state", new_callable=AsyncMock) as mock_delete_thread_state, patch("vdiagent.server.delete_session") as mock_delete_session:
        response = client.delete(
            "/api/v1/sessions/thread-1",
            headers={"Authorization": f"Bearer {auth_token}"},
        )

        assert response.status_code == 200
        assert response.json() == {"thread_id": "thread-1", "deleted": True}
        mock_access.assert_called_once_with("thread-1", "test_user")
        mock_delete_thread_state.assert_called_once_with("thread-1")
        mock_delete_session.assert_called_once_with("thread-1")


def test_history_rejects_session_owned_by_another_user(auth_token, monkeypatch):
    monkeypatch.setattr("vdiagent.server.ensure_web_session_access", lambda thread_id, user_id: (_ for _ in ()).throw(PermissionError("forbidden")), raising=False)

    response = client.get(
        "/api/v1/history/thread-1",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 403


def test_history_returns_404_when_session_missing(auth_token, monkeypatch):
    monkeypatch.setattr("vdiagent.server.ensure_web_session_access", lambda thread_id, user_id: (_ for _ in ()).throw(LookupError("missing")), raising=False)

    response = client.get(
        "/api/v1/history/thread-1",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 404


def test_history_uses_web_scoped_thread_id(auth_token, monkeypatch):
    captured = {}

    monkeypatch.setattr("vdiagent.server.ensure_web_session_access", lambda thread_id, user_id: None, raising=False)

    async def fake_aget_state(config):
        captured["config"] = config
        return type("State", (), {"values": {"messages": []}})()

    monkeypatch.setattr("vdiagent.server.graph.aget_state", fake_aget_state)

    response = client.get(
        "/api/v1/history/thread-1",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert captured["config"]["configurable"]["thread_id"] == "web:thread-1"


def test_websocket_rejects_thread_owned_by_another_user(auth_token, monkeypatch):
    processed_events = []

    monkeypatch.setattr("vdiagent.server.ensure_web_session_access", lambda thread_id, user_id: (_ for _ in ()).throw(PermissionError("forbidden")), raising=False)

    class DummyChannel:
        def register_ws(self, session_id, ws):
            raise AssertionError("register_ws should not be called for forbidden sessions")

    monkeypatch.setattr("vdiagent.server.gateway.get_channel", lambda platform: DummyChannel())

    async def fake_process_event(event):
        processed_events.append(event)

    monkeypatch.setattr("vdiagent.server.agent_service.process_event", fake_process_event)

    with pytest.raises(Exception):
        with client.websocket_connect(f"/ws/chat?token={auth_token}") as websocket:
            websocket.send_text(json.dumps({"thread_id": "thread-1", "text": "hello"}))
            websocket.receive_text()

    assert processed_events == []


def test_websocket_unregisters_session_on_disconnect(auth_token, monkeypatch):
    calls = []

    monkeypatch.setattr("vdiagent.server.ensure_web_session_access", lambda thread_id, user_id: None, raising=False)

    class DummyChannel:
        def register_ws(self, session_id, ws):
            calls.append(("register", session_id))

        def unregister_ws(self, session_id, ws=None):
            calls.append(("unregister", session_id))

    monkeypatch.setattr("vdiagent.server.gateway.get_channel", lambda platform: DummyChannel())

    async def fake_process_event(event):
        return None

    monkeypatch.setattr("vdiagent.server.agent_service.process_event", fake_process_event)

    with client.websocket_connect(f"/ws/chat?token={auth_token}") as websocket:
        websocket.send_text(json.dumps({"thread_id": "thread-1", "text": "hello"}))

    assert ("register", "thread-1") in calls
    assert ("unregister", "thread-1") in calls


def test_websocket_updates_session_activity_on_message(auth_token, monkeypatch):
    calls = []

    monkeypatch.setattr("vdiagent.server.ensure_web_session_access", lambda thread_id, user_id: None, raising=False)

    class DummyChannel:
        def register_ws(self, session_id, ws):
            calls.append(("register", session_id))

        def unregister_ws(self, session_id, ws=None):
            calls.append(("unregister", session_id))

    monkeypatch.setattr("vdiagent.server.gateway.get_channel", lambda platform: DummyChannel())
    monkeypatch.setattr("vdiagent.server.update_session_activity", lambda thread_id, preview=None: calls.append(("touch", thread_id, preview)))

    async def fake_process_event(event):
        calls.append(("process", event.conversation_id))

    monkeypatch.setattr("vdiagent.server.agent_service.process_event", fake_process_event)

    with client.websocket_connect(f"/ws/chat?token={auth_token}") as websocket:
        websocket.send_text(json.dumps({"thread_id": "thread-1", "text": "hello"}))

    assert ("touch", "thread-1", "hello") in calls
    assert calls.index(("touch", "thread-1", "hello")) < calls.index(("process", "thread-1"))
