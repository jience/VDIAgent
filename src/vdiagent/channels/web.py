import json
import logging
import uuid
from typing import Any, Dict, Optional, Callable, TYPE_CHECKING
from vdiagent.channels.base import BaseChannel
from vdiagent.models import UnifiedEvent, PlatformType, IMEventType, UnifiedResponse, ResponseType
from vdiagent.persistence import update_session_activity

if TYPE_CHECKING:
    from fastapi import WebSocket
else:
    WebSocket = Any

logger = logging.getLogger("vdiagent.channels.web")

class WebChannel(BaseChannel):
    def __init__(self):
        self.active_websockets: Dict[str, list[WebSocket]] = {}
        self.on_event_received: Optional[Callable] = None

    async def start_listening(self, event_handler: Callable[[UnifiedEvent], Any]):
        # The WebSocket lifecycle is managed by FastAPI server.py
        self.on_event_received = event_handler

    async def send(self, user_id: str, response: UnifiedResponse, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        """Sends a response to the Web client via WebSocket."""
        target_id = conversation_id or user_id
        logger.info(f"WebChannel: Attempting to send to '{target_id}'. Active sessions: {list(self.active_websockets.keys())}")
        
        sockets = list(self.active_websockets.get(target_id, []))
        if sockets:
            failed_sockets = []
            delivered = 0
            message_id = response.message_id or uuid.uuid4().hex

            if response.response_type == ResponseType.TEXT and conversation_id:
                update_session_activity(conversation_id, response.content)

            for ws in sockets:
                try:
                    if response.response_type == ResponseType.TEXT:
                        await ws.send_json({
                            "type": "chunk",
                            "content": response.content,
                            "message_id": message_id,
                        })
                        await ws.send_json({
                            "type": "end",
                            "message_id": message_id,
                        })
                    else:
                        await ws.send_json({
                            "type": "card", 
                            "response_type": response.response_type.value,
                            "title": response.title,
                            "content": response.content,
                            "buttons": response.buttons,
                            "message_id": message_id,
                        })
                    delivered += 1
                except Exception as e:
                    logger.error(f"Failed to send to Web WS for {target_id}: {e}")
                    failed_sockets.append(ws)

            for ws in failed_sockets:
                self.unregister_ws(target_id, ws)

            if delivered > 0:
                return {"status": "sent", "delivered": delivered}
            return {"status": "failed", "error": "all_websockets_failed"}
        logger.warning(f"WebChannel: No active WebSocket found for '{target_id}'")
        return {"status": "no_active_ws"}

    def register_ws(self, session_id: str, ws: WebSocket):
        sockets = self.active_websockets.setdefault(session_id, [])
        if ws not in sockets:
            sockets.append(ws)

    def unregister_ws(self, session_id: str, ws: Optional[WebSocket] = None):
        if ws is None:
            self.active_websockets.pop(session_id, None)
            return

        sockets = self.active_websockets.get(session_id)
        if not sockets:
            return

        self.active_websockets[session_id] = [active_ws for active_ws in sockets if active_ws is not ws]
        if not self.active_websockets[session_id]:
            self.active_websockets.pop(session_id, None)
