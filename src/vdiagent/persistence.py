import os
import inspect
from contextlib import AsyncExitStack
from importlib import import_module
from typing import Optional


def _connect(conn_info: str):
    psycopg_module = import_module("psycopg")
    return psycopg_module.Connection.connect(conn_info)

_checkpointer = None
_checkpointer_exit_stack = None
DEFAULT_SESSION_TITLE = "New Conversation"


def _create_in_memory_saver():
    memory_module = import_module("langgraph.checkpoint.memory")
    saver_cls = getattr(memory_module, "InMemorySaver", None) or getattr(memory_module, "MemorySaver")
    return saver_cls()


async def init_checkpointer():
    global _checkpointer, _checkpointer_exit_stack

    if _checkpointer is not None:
        return _checkpointer

    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")

    try:
        postgres_aio_module = import_module("langgraph.checkpoint.postgres.aio")
        AsyncPostgresSaver = postgres_aio_module.AsyncPostgresSaver
        exit_stack = AsyncExitStack()
        saver = await exit_stack.enter_async_context(AsyncPostgresSaver.from_conn_string(conn_info))
        await saver.setup()
        _checkpointer = saver
        _checkpointer_exit_stack = exit_stack
    except Exception as e:
        print(f"Warning: Could not initialize AsyncPostgresSaver: {e}")
        _checkpointer = _create_in_memory_saver()
        _checkpointer_exit_stack = None

    return _checkpointer


async def close_checkpointer():
    global _checkpointer, _checkpointer_exit_stack

    if _checkpointer_exit_stack is not None:
        await _checkpointer_exit_stack.aclose()

    _checkpointer = None
    _checkpointer_exit_stack = None

def get_checkpointer():
    """Returns the initialized checkpointer, or an in-memory fallback before startup."""
    return _checkpointer or _create_in_memory_saver()


async def delete_checkpoint_thread_state(thread_id: str):
    """Deletes checkpoint state for a thread when the active saver supports it."""
    checkpointer = get_checkpointer()
    if checkpointer is None:
        return {"status": "missing", "strategy": None}

    candidate_calls = [
        ("adelete_thread", (thread_id,)),
        ("delete_thread", (thread_id,)),
        ("adelete", ({"configurable": {"thread_id": thread_id}},)),
        ("delete", ({"configurable": {"thread_id": thread_id}},)),
    ]

    for method_name, args in candidate_calls:
        method = getattr(checkpointer, method_name, None)
        if method is None:
            continue
        result = method(*args)
        if inspect.isawaitable(result):
            await result
        return {"status": "deleted", "strategy": method_name}

    removed_from_memory = False
    for attr_name in ("storage", "writes", "blobs"):
        storage = getattr(checkpointer, attr_name, None)
        if isinstance(storage, dict):
            for key in list(storage.keys()):
                if thread_id in str(key):
                    storage.pop(key, None)
                    removed_from_memory = True

    if removed_from_memory:
        return {"status": "deleted", "strategy": "in_memory_storage"}

    return {"status": "unsupported", "strategy": None}

def init_session_table():
    """Initializes the vdi_sessions table for managing web UI sessions."""
    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        with _connect(conn_info) as conn:
            with conn.cursor() as cur:
                # Create the table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS vdi_sessions (
                        thread_id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        title TEXT,
                        last_message_preview TEXT,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                cur.execute("""
                    ALTER TABLE vdi_sessions
                    ADD COLUMN IF NOT EXISTS last_message_preview TEXT;
                """)
                # Create an index on user_id
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_vdi_sessions_user_id ON vdi_sessions (user_id);
                """)
                conn.commit()
    except Exception as e:
        print(f"Warning: Could not initialize vdi_sessions table: {e}")

def get_user_sessions(user_id: str):
    """Retrieves all sessions for a specific user."""
    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        with _connect(conn_info) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT thread_id, user_id, title, last_message_preview, created_at, updated_at 
                    FROM vdi_sessions 
                    WHERE user_id = %s 
                    ORDER BY updated_at DESC
                """, (user_id,))
                rows = cur.fetchall()
                return [
                    {
                        "thread_id": r[0],
                        "user_id": r[1],
                        "title": r[2],
                        "last_message_preview": r[3],
                        "created_at": r[4],
                        "updated_at": r[5]
                    } for r in rows
                ]
    except Exception as e:
        print(f"Error fetching user sessions: {e}")
        return []

def get_session(thread_id: str):
    """Retrieves a single session by thread_id."""
    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        with _connect(conn_info) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT thread_id, user_id, title, last_message_preview, created_at, updated_at
                    FROM vdi_sessions
                    WHERE thread_id = %s
                """, (thread_id,))
                row = cur.fetchone()
                if not row:
                    return None
                return {
                    "thread_id": row[0],
                    "user_id": row[1],
                    "title": row[2],
                    "last_message_preview": row[3],
                    "created_at": row[4],
                    "updated_at": row[5],
                }
    except Exception as e:
        print(f"Error fetching session: {e}")
        return None

def create_session(thread_id: str, user_id: str, title: Optional[str] = None):
    """Creates a new session record in the database."""
    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        with _connect(conn_info) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO vdi_sessions (thread_id, user_id, title)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (thread_id) DO NOTHING
                """, (thread_id, user_id, title))
                conn.commit()
    except Exception as e:
        print(f"Error creating session: {e}")


def set_session_title_if_empty(thread_id: str, title: str):
    """Sets a session title only when the current title is missing or still the default placeholder."""
    normalized_title = " ".join(title.split())
    if not normalized_title:
        return

    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        with _connect(conn_info) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE vdi_sessions
                    SET title = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE thread_id = %s
                      AND (title IS NULL OR TRIM(title) = '' OR title = %s)
                """, (normalized_title, thread_id, DEFAULT_SESSION_TITLE))
                conn.commit()
    except Exception as e:
        print(f"Error setting session title: {e}")


def update_session_title(thread_id: str, title: str):
    """Overwrites the current session title."""
    normalized_title = " ".join(title.split())
    if not normalized_title:
        return

    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        with _connect(conn_info) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE vdi_sessions
                    SET title = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE thread_id = %s
                """, (normalized_title, thread_id))
                conn.commit()
    except Exception as e:
        print(f"Error updating session title: {e}")


def _normalize_preview(preview: str) -> str:
    normalized_preview = " ".join(preview.split())
    if len(normalized_preview) <= 96:
        return normalized_preview
    return f"{normalized_preview[:96].rstrip()}..."


def update_session_activity(thread_id: str, preview: Optional[str] = None):
    """Refreshes session activity metadata and optionally stores the latest preview."""
    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        with _connect(conn_info) as conn:
            with conn.cursor() as cur:
                if preview is None:
                    cur.execute("""
                        UPDATE vdi_sessions
                        SET updated_at = CURRENT_TIMESTAMP
                        WHERE thread_id = %s
                    """, (thread_id,))
                else:
                    cur.execute("""
                        UPDATE vdi_sessions
                        SET last_message_preview = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE thread_id = %s
                    """, (_normalize_preview(preview), thread_id))
                conn.commit()
    except Exception as e:
        print(f"Error updating session activity: {e}")


def touch_session(thread_id: str):
    """Refreshes updated_at for an existing session."""
    update_session_activity(thread_id)


def delete_session(thread_id: str):
    """Deletes a session record permanently."""
    conn_info = os.getenv("POSTGRES_URL", "postgresql://user:pass@localhost:5432/vdiagent")
    try:
        with _connect(conn_info) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM vdi_sessions
                    WHERE thread_id = %s
                """, (thread_id,))
                conn.commit()
    except Exception as e:
        print(f"Error deleting session: {e}")
