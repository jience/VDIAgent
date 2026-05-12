from fastapi import FastAPI, Request, HTTPException, Security, Depends, WebSocket, WebSocketDisconnect, BackgroundTasks
from pydantic import BaseModel
from vdiagent.agent import create_vdi_graph
from vdiagent.gateway import gateway
from vdiagent.channels.wecom import WeComChannel
from vdiagent.channels.dingtalk import DingTalkChannel
from vdiagent.channels.lark import LarkChannel
from vdiagent.channels.web import WebChannel
from vdiagent.agent_service import agent_service, build_agent_thread_id
from vdiagent.platform_events import PlatformEventListener
from vdiagent.tools import inspect_system
from vdiagent.logging_config import configure_logging
from vdiagent.auth import verify_jwt, get_user_id_from_token
from vdiagent.i18n import get_all_translations
from vdiagent.models import UnifiedEvent, PlatformType, IMEventType, UnifiedResponse, ResponseType, AlertPayload
from vdiagent.persistence import (
    get_user_sessions, 
    create_session, 
    init_session_table,
    get_session,
    set_session_title_if_empty,
    update_session_title as persist_session_title,
    update_session_activity,
    delete_session,
    delete_checkpoint_thread_state,
    init_checkpointer,
    close_checkpointer,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_client import Counter
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import os
import asyncio
import uuid
import json
import logging
from datetime import datetime

configure_logging()
logger = logging.getLogger("vdiagent")

app = FastAPI()
Instrumentator().instrument(app).expose(app)
app.state.platform_event_listener = None


class SessionTitleUpdateRequest(BaseModel):
    title: str

# CORS Configuration
origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve Web UI static files
web_ui_path = os.path.join(os.path.dirname(__file__), "web/dist")
web_ui_index = os.path.join(web_ui_path, "index.html")

def serve_web_ui():
    if not os.path.exists(web_ui_index):
        raise HTTPException(status_code=404, detail="Web UI not built")
    return FileResponse(web_ui_index)

def ensure_web_session_access(thread_id: str, user_id: str):
    session = get_session(thread_id)
    if not session:
        raise LookupError("Session not found")
    if session["user_id"] != user_id:
        raise PermissionError("Forbidden")
    return session


async def delete_web_thread_state(thread_id: str):
    scoped_thread_id = build_agent_thread_id(PlatformType.WEB, thread_id)
    result = await delete_checkpoint_thread_state(scoped_thread_id)
    if result["status"] == "deleted":
        logger.info(
            "Deleted checkpoint state for %s using %s",
            scoped_thread_id,
            result["strategy"],
        )
    elif result["status"] == "missing":
        logger.warning("No active checkpointer when deleting %s", scoped_thread_id)
    else:
        logger.warning(
            "Active checkpointer does not support deleting %s",
            scoped_thread_id,
        )

@app.get("/web")
async def web_entry():
    return serve_web_ui()

@app.get("/web/chat")
async def web_chat_entry():
    return serve_web_ui()

if os.path.exists(web_ui_path):
    app.mount("/web", StaticFiles(directory=web_ui_path, html=True), name="web")

graph = agent_service.graph
scheduler = AsyncIOScheduler()

# Custom Metrics
AGENT_MESSAGES_TOTAL = Counter("vdi_agent_messages_total", "Total messages processed by the agent", ["platform"])

async def run_scheduled_inspection():
    """Runs the system inspection tool and pushes the report to the admin."""
    report = await inspect_system.ainvoke({})
    target_admin = os.getenv("ADMIN_IM_USER_ID", "default_admin")
    
    response = UnifiedResponse(
        response_type=ResponseType.MARKDOWN,
        content=report
    )
    
    for platform in [PlatformType.WECOM, PlatformType.DINGTALK, PlatformType.LARK]:
        try:
            # Check if channel is registered
            try:
                gateway.get_channel(platform)
                await gateway.send_response(user_id=target_admin, platform=platform, response=response)
            except ValueError:
                continue # Skip if channel not configured
        except Exception as e:
            logger.error(f"Failed to send scheduled report to {platform.value}: {e}")


def create_platform_event_listener():
    ws_url = _get_env_value("VDI_WS_URL")
    auth_token = _get_env_value("VDI_AUTH_TOKEN")
    if not ws_url:
        return None
    return PlatformEventListener(
        url=ws_url,
        auth_token=auth_token,
        event_handler=agent_service.handle_platform_event,
    )


def _get_env_value(key: str):
    value = os.getenv(key)
    if value is None:
        return None
    value = value.strip()
    return value or None


def validate_vdi_integration_config():
    base_url = _get_env_value("VDI_BASE_URL")
    auth_token = _get_env_value("VDI_AUTH_TOKEN")
    ws_url = _get_env_value("VDI_WS_URL")
    http_timeout = _get_env_value("VDI_HTTP_TIMEOUT")
    tls_verify = _get_env_value("VDI_TLS_VERIFY")

    if base_url and not auth_token:
        raise RuntimeError("VDI_AUTH_TOKEN must be set when VDI_BASE_URL is configured")
    if not base_url and (http_timeout or tls_verify):
        raise RuntimeError("VDI_BASE_URL must be set when HTTP-specific VDI options are configured")

    return {
        "http_enabled": bool(base_url),
        "websocket_enabled": bool(ws_url),
    }

@app.on_event("startup")
async def startup_event():
    validate_vdi_integration_config()
    # Initialize DB tables
    init_session_table()
    await init_checkpointer()
    global graph
    graph = agent_service.reset_graph()
    event_loop = asyncio.get_running_loop()
    
    # Define common dispatch helper
    def dispatch_event(event):
        logger.info(f"Gateway: Received event from {event.platform.value}")
        asyncio.run_coroutine_threadsafe(agent_service.process_event(event), event_loop)

    # 1. Register Web Channel (Always Enabled)
    web_channel = WebChannel()
    gateway.register_channel(PlatformType.WEB, web_channel)
    await web_channel.start_listening(dispatch_event)
    logger.info("Web channel enabled")

    # Optional IM Channels
    im_configs = [
        (PlatformType.LARK, LarkChannel, ["LARK_APP_ID", "LARK_APP_SECRET"]),
        (PlatformType.DINGTALK, DingTalkChannel, ["DINGTALK_APP_KEY", "DINGTALK_APP_SECRET"]),
        (PlatformType.WECOM, WeComChannel, ["WECOM_BOT_ID", "WECOM_SECRET"]),
    ]

    for platform, channel_class, required_keys in im_configs:
        config = {k.lower().replace(f"{platform.value}_", ""): os.getenv(k) for k in required_keys}
        # Add platform-specific optional keys
        if platform == PlatformType.WECOM:
            config["corp_id"] = os.getenv("WECOM_CORP_ID")
            config["agent_id"] = os.getenv("WECOM_AGENT_ID", "0")
        elif platform == PlatformType.DINGTALK:
            config["robot_code"] = os.getenv("DINGTALK_ROBOT_CODE")

        # Check if core required keys are present
        if all(config.get(k.lower().replace(f"{platform.value}_", "")) for k in required_keys):
            try:
                channel = channel_class(config)
                gateway.register_channel(platform, channel)
                await channel.start_listening(dispatch_event)
                logger.info(f"Initialized {platform.value} channel")
            except Exception as e:
                logger.error(f"Failed to initialize {platform.value}: {e}")
        else:
            logger.info(f"Skipping {platform.value} channel (missing configuration)")

    listener = None
    try:
        listener = create_platform_event_listener()
        if listener is None:
            logger.info("Platform websocket listener disabled (missing configuration)")
        else:
            await listener.start()
            app.state.platform_event_listener = listener
            logger.info("Platform websocket listener enabled")
    except Exception as e:
        app.state.platform_event_listener = None
        logger.error(f"Failed to initialize platform websocket listener: {e}")

    # Schedule inspection
    scheduler.add_job(run_scheduled_inspection, 'interval', hours=4)
    scheduler.start()

@app.on_event("shutdown")
async def stop_scheduler():
    listener = getattr(app.state, "platform_event_listener", None)
    app.state.platform_event_listener = None

    if listener is not None:
        try:
            await listener.stop()
        except Exception as e:
            logger.error(f"Failed to stop platform websocket listener: {e}")

    try:
        scheduler.shutdown()
    except Exception as e:
        logger.error(f"Failed to stop scheduler: {e}")

    await close_checkpointer()

@app.get("/api/v1/i18n")
async def get_translations(lang: str = None):
    return get_all_translations(lang)

@app.get("/api/v1/sessions")
async def list_sessions(user: dict = Security(verify_jwt)):
    return get_user_sessions(user["user_id"])

@app.post("/api/v1/sessions")
async def new_session(user: dict = Security(verify_jwt)):
    thread_id = str(uuid.uuid4())
    create_session(thread_id, user["user_id"])
    return {"thread_id": thread_id}


@app.patch("/api/v1/sessions/{thread_id}")
async def rename_session(thread_id: str, payload: SessionTitleUpdateRequest, user: dict = Security(verify_jwt)):
    try:
        ensure_web_session_access(thread_id, user["user_id"])
    except LookupError:
        raise HTTPException(status_code=404, detail="Session not found")
    except PermissionError:
        raise HTTPException(status_code=403, detail="Forbidden")

    normalized_title = " ".join(payload.title.split())
    if not normalized_title:
        raise HTTPException(status_code=400, detail="Title cannot be empty")

    persist_session_title(thread_id, normalized_title)
    return {"thread_id": thread_id, "title": normalized_title}


@app.patch("/api/v1/sessions/{thread_id}/auto-title")
async def auto_update_session_title(thread_id: str, payload: SessionTitleUpdateRequest, user: dict = Security(verify_jwt)):
    try:
        ensure_web_session_access(thread_id, user["user_id"])
    except LookupError:
        raise HTTPException(status_code=404, detail="Session not found")
    except PermissionError:
        raise HTTPException(status_code=403, detail="Forbidden")

    normalized_title = " ".join(payload.title.split())
    if not normalized_title:
        raise HTTPException(status_code=400, detail="Title cannot be empty")

    set_session_title_if_empty(thread_id, normalized_title)
    return {"thread_id": thread_id, "title": normalized_title}


@app.delete("/api/v1/sessions/{thread_id}")
async def remove_session(thread_id: str, user: dict = Security(verify_jwt)):
    try:
        ensure_web_session_access(thread_id, user["user_id"])
    except LookupError:
        raise HTTPException(status_code=404, detail="Session not found")
    except PermissionError:
        raise HTTPException(status_code=403, detail="Forbidden")

    await delete_web_thread_state(thread_id)
    delete_session(thread_id)
    return {"thread_id": thread_id, "deleted": True}

@app.get("/api/v1/history/{thread_id}")
async def get_history(thread_id: str, user: dict = Security(verify_jwt)):
    try:
        ensure_web_session_access(thread_id, user["user_id"])
    except LookupError:
        raise HTTPException(status_code=404, detail="Session not found")
    except PermissionError:
        raise HTTPException(status_code=403, detail="Forbidden")

    config = {"configurable": {"thread_id": build_agent_thread_id(PlatformType.WEB, thread_id)}}
    state = await graph.aget_state(config)
    messages = state.values.get("messages", []) if state.values else []
    history = []
    for m in messages:
        role = "user" if m.type == "human" else "assistant"
        if m.type in ["human", "ai"]:
             history.append({"role": role, "content": m.content, "timestamp": datetime.now().isoformat()})
    return history

@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    await websocket.accept()
    token = websocket.query_params.get("token")
    user_id = get_user_id_from_token(token)
    if not user_id:
        await websocket.close(code=4001)
        return
    
    # Register this WS in WebChannel
    try:
        web_channel = gateway.get_channel(PlatformType.WEB)
    except ValueError:
        await websocket.close(code=1011)
        return
    
    try:
        registered_thread_id = None
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            thread_id = payload.get("thread_id")
            text = payload.get("text")
            if not thread_id or not text:
                continue

            try:
                ensure_web_session_access(thread_id, user_id)
            except LookupError:
                await websocket.close(code=4404)
                return
            except PermissionError:
                await websocket.close(code=4403)
                return
            
            # Register WS for this session/thread for async replies
            if registered_thread_id and registered_thread_id != thread_id:
                web_channel.unregister_ws(registered_thread_id, websocket)
            web_channel.register_ws(thread_id, websocket)
            registered_thread_id = thread_id
            update_session_activity(thread_id, text)
            
            event = UnifiedEvent(
                platform=PlatformType.WEB,
                event_type=IMEventType.MESSAGE,
                user_id=user_id,
                conversation_id=thread_id,
                text=text,
                raw_payload=payload
            )
            
            AGENT_MESSAGES_TOTAL.labels(platform="web").inc()
            # Dispatch to AgentService (Async)
            await agent_service.process_event(event)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.close()
        except:
            pass
    finally:
        if 'registered_thread_id' in locals() and registered_thread_id:
            web_channel.unregister_ws(registered_thread_id, websocket)

@app.post("/alerts")
async def receive_alert(alert: AlertPayload):
    target_admin = os.getenv("ADMIN_IM_USER_ID", "default_admin")
    response = UnifiedResponse(
        response_type=ResponseType.ALERT_CARD,
        title=alert.title,
        content=alert.description,
        level=alert.level,
        target_id=alert.target_id
    )
    results = []
    for platform in [PlatformType.WECOM, PlatformType.DINGTALK, PlatformType.LARK]:
        try:
            # Check if channel is registered
            try:
                gateway.get_channel(platform)
                await gateway.send_response(user_id=target_admin, platform=platform, response=response)
                results.append({platform.value: "sent"})
            except ValueError:
                results.append({platform.value: "skipped", "reason": "not_configured"})
        except Exception as e:
            results.append({platform.value: "failed", "error": str(e)})
    return {"status": "processed", "results": results}

@app.post("/webhook")
async def handle_webhook(payload: dict):
    routed = await agent_service.handle_platform_event(payload)
    if not routed:
        task_id = payload.get("task_id")
        status = payload.get("status")
        if task_id and status:
            logger.warning("Falling back to legacy webhook routing for task_id=%s", task_id)
            config = {"configurable": {"thread_id": task_id}}
            await graph.aupdate_state(config, {"messages": [f"Platform notification: Task {task_id} {status}"]})
    return {"message": "Platform event processed", "routed": routed}
