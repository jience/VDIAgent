import pytest
import asyncio
from unittest import mock
import vdiagent.persistence
from vdiagent.persistence import init_session_table


class AsyncValue:
    def __init__(self, value):
        self.value = value
        self.awaited = 0

    async def __call__(self, *args, **kwargs):
        self.awaited += 1
        return self.value


class FakeAsyncExitStack:
    def __init__(self, return_value):
        self.return_value = return_value
        self.entered = 0
        self.closed = 0

    async def enter_async_context(self, context_manager):
        self.entered += 1
        return self.return_value

    async def aclose(self):
        self.closed += 1


class FakeCursor:
    def __init__(self):
        self.executed = []
        self.fetchone_result = None

    def execute(self, query, params=None):
        self.executed.append((query, params))

    def fetchone(self):
        return self.fetchone_result

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeConnection:
    def __init__(self):
        self.cursor_instance = FakeCursor()
        self.commits = 0

    def cursor(self):
        return self.cursor_instance

    def commit(self):
        self.commits += 1

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeAsyncDeleteSaver:
    def __init__(self):
        self.deleted = []

    async def adelete_thread(self, thread_id):
        self.deleted.append(thread_id)


class UnsupportedSaver:
    pass

def test_session_table_creation():
    # This test ensures the function runs without error
    # In a real environment, it would verify the table in the DB
    init_session_table()
    assert True


def test_get_checkpointer_uses_postgres_saver_when_available(monkeypatch):
    fake_saver = type("FakeSaver", (), {})()
    fake_saver.setup = AsyncValue(None)
    fake_exit_stack = FakeAsyncExitStack(fake_saver)

    class FakeAsyncPostgresSaver:
        @classmethod
        def from_conn_string(cls, conn_info):
            return object()

    monkeypatch.setattr("vdiagent.persistence._checkpointer", None)
    monkeypatch.setattr("vdiagent.persistence._checkpointer_exit_stack", None)
    monkeypatch.setattr("vdiagent.persistence.AsyncExitStack", lambda: fake_exit_stack)
    monkeypatch.setattr(
        "vdiagent.persistence.import_module",
        lambda name: mock.Mock(AsyncPostgresSaver=FakeAsyncPostgresSaver)
    )

    checkpointer = asyncio.run(vdiagent.persistence.init_checkpointer())

    assert checkpointer is fake_saver
    assert fake_saver.setup.awaited == 1
    assert vdiagent.persistence.get_checkpointer() is fake_saver


def test_get_checkpointer_falls_back_to_memory_saver(monkeypatch):
    fake_memory_saver = object()

    def fake_import_module(name):
        if name == "langgraph.checkpoint.postgres.aio":
            raise ImportError("missing postgres saver")
        return mock.Mock(InMemorySaver=lambda: fake_memory_saver)

    monkeypatch.setattr("vdiagent.persistence._checkpointer", None)
    monkeypatch.setattr("vdiagent.persistence.import_module", fake_import_module)

    checkpointer = asyncio.run(vdiagent.persistence.init_checkpointer())

    assert checkpointer is fake_memory_saver


def test_get_checkpointer_returns_memory_fallback_before_startup(monkeypatch):
    fake_memory_saver = object()

    monkeypatch.setattr("vdiagent.persistence._checkpointer", None)
    monkeypatch.setattr("vdiagent.persistence._create_in_memory_saver", lambda: fake_memory_saver)

    assert vdiagent.persistence.get_checkpointer() is fake_memory_saver


def test_close_checkpointer_clears_initialized_state(monkeypatch):
    fake_exit_stack = FakeAsyncExitStack(object())

    monkeypatch.setattr("vdiagent.persistence._checkpointer", object())
    monkeypatch.setattr("vdiagent.persistence._checkpointer_exit_stack", fake_exit_stack)

    asyncio.run(vdiagent.persistence.close_checkpointer())

    assert fake_exit_stack.closed == 1
    assert vdiagent.persistence._checkpointer is None
    assert vdiagent.persistence._checkpointer_exit_stack is None


def test_touch_session_updates_timestamp_and_commits(monkeypatch):
    fake_connection = FakeConnection()

    monkeypatch.setattr("vdiagent.persistence._connect", lambda conn_info: fake_connection)

    vdiagent.persistence.touch_session("thread-1")

    assert fake_connection.commits == 1
    assert len(fake_connection.cursor_instance.executed) == 1
    query, params = fake_connection.cursor_instance.executed[0]
    assert "UPDATE vdi_sessions" in query
    assert "updated_at = CURRENT_TIMESTAMP" in query
    assert params == ("thread-1",)


def test_create_session_uses_empty_title_by_default(monkeypatch):
    fake_connection = FakeConnection()

    monkeypatch.setattr("vdiagent.persistence._connect", lambda conn_info: fake_connection)

    vdiagent.persistence.create_session("thread-1", "user-1")

    assert fake_connection.commits == 1
    query, params = fake_connection.cursor_instance.executed[0]
    assert "INSERT INTO vdi_sessions" in query
    assert params == ("thread-1", "user-1", None)


def test_set_session_title_if_empty_updates_placeholder_title(monkeypatch):
    fake_connection = FakeConnection()

    monkeypatch.setattr("vdiagent.persistence._connect", lambda conn_info: fake_connection)

    vdiagent.persistence.set_session_title_if_empty("thread-1", "First user prompt")

    assert fake_connection.commits == 1
    query, params = fake_connection.cursor_instance.executed[0]
    assert "UPDATE vdi_sessions" in query
    assert "SET title = %s" in query
    assert "updated_at = CURRENT_TIMESTAMP" in query
    assert "title IS NULL" in query
    assert "title = %s" in query
    assert params == ("First user prompt", "thread-1", "New Conversation")


def test_set_session_title_if_empty_skips_blank_titles(monkeypatch):
    fake_connection = FakeConnection()

    monkeypatch.setattr("vdiagent.persistence._connect", lambda conn_info: fake_connection)

    vdiagent.persistence.set_session_title_if_empty("thread-1", "   ")

    assert fake_connection.commits == 0
    assert fake_connection.cursor_instance.executed == []


def test_update_session_title_overwrites_existing_title(monkeypatch):
    fake_connection = FakeConnection()

    monkeypatch.setattr("vdiagent.persistence._connect", lambda conn_info: fake_connection)

    vdiagent.persistence.update_session_title("thread-1", "Renamed session")

    assert fake_connection.commits == 1
    query, params = fake_connection.cursor_instance.executed[0]
    assert "UPDATE vdi_sessions" in query
    assert "SET title = %s" in query
    assert "updated_at = CURRENT_TIMESTAMP" in query
    assert params == ("Renamed session", "thread-1")


def test_update_session_activity_updates_preview_and_timestamp(monkeypatch):
    fake_connection = FakeConnection()

    monkeypatch.setattr("vdiagent.persistence._connect", lambda conn_info: fake_connection)

    vdiagent.persistence.update_session_activity("thread-1", "Latest assistant reply")

    assert fake_connection.commits == 1
    query, params = fake_connection.cursor_instance.executed[0]
    assert "UPDATE vdi_sessions" in query
    assert "last_message_preview = %s" in query
    assert "updated_at = CURRENT_TIMESTAMP" in query
    assert params == ("Latest assistant reply", "thread-1")


def test_delete_session_removes_session_record(monkeypatch):
    fake_connection = FakeConnection()

    monkeypatch.setattr("vdiagent.persistence._connect", lambda conn_info: fake_connection)

    vdiagent.persistence.delete_session("thread-1")

    assert fake_connection.commits == 1
    query, params = fake_connection.cursor_instance.executed[0]
    assert "DELETE FROM vdi_sessions" in query
    assert params == ("thread-1",)


def test_delete_checkpoint_thread_state_uses_supported_async_delete(monkeypatch):
    fake_saver = FakeAsyncDeleteSaver()

    monkeypatch.setattr("vdiagent.persistence.get_checkpointer", lambda: fake_saver)

    result = asyncio.run(vdiagent.persistence.delete_checkpoint_thread_state("web:thread-1"))

    assert result == {"status": "deleted", "strategy": "adelete_thread"}
    assert fake_saver.deleted == ["web:thread-1"]


def test_delete_checkpoint_thread_state_reports_unsupported_saver(monkeypatch):
    monkeypatch.setattr("vdiagent.persistence.get_checkpointer", lambda: UnsupportedSaver())

    result = asyncio.run(vdiagent.persistence.delete_checkpoint_thread_state("web:thread-1"))

    assert result == {"status": "unsupported", "strategy": None}
