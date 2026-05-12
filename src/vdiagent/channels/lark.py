import httpx
import json
import logging
import asyncio
import base64
import http
import traceback
import threading
import time
from typing import Any, Dict, Optional, Callable
from vdiagent.channels.base import BaseChannel
from vdiagent.models import UnifiedEvent, IMEventType, PlatformType, UnifiedResponse, ResponseType
from vdiagent.i18n import get_i18n_text

logger = logging.getLogger("vdiagent.channels.lark")

# Explicit imports from Lark SDK
lark_available = False
EventDispatcherHandler = None
ws = None
LogLevel = None
P2ImMessageReceiveV1 = Any
LarkJSON = None
LarkFrame = None
LarkFrameType = None
LarkMessageType = None
LarkResponse = None
HEADER_TYPE = None
HEADER_BIZ_RT = None

try:
    import lark_oapi
    from lark_oapi import EventDispatcherHandler, LogLevel, ws
    from lark_oapi.core.json import JSON as LarkJSON
    from lark_oapi.api.im.v1 import P2ImMessageReceiveV1
    from lark_oapi.ws.const import HEADER_TYPE, HEADER_BIZ_RT
    from lark_oapi.ws.enum import FrameType as LarkFrameType, MessageType as LarkMessageType
    from lark_oapi.ws.model import Response as LarkResponse
    from lark_oapi.ws.pb.pbbp2_pb2 import Frame as LarkFrame
    lark_available = True
except ImportError:
    logger.error("Lark SDK component import failed. Please ensure lark-oapi>=1.0.0 is installed.")
except Exception as e:
    logger.error(f"Unexpected error during Lark SDK initialization: {e}")

class LarkClient:
    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self._token = None
        self._token_expires = 0

    async def get_token(self) -> str:
        if self._token and time.time() < self._token_expires:
            return self._token
        
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {"app_id": self.app_id, "app_secret": self.app_secret}
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.post(url, json=payload, timeout=10.0)
            resp.raise_for_status()
            data = resp.json()
            if data.get("code") != 0:
                raise Exception(f"Lark Token Error: {data.get('msg')}")
            self._token = data.get("tenant_access_token")
            self._token_expires = time.time() + data.get("expire", 7200) - 300
            return self._token

    async def post_message(self, payload: dict) -> dict:
        token = await self.get_token()
        url = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.post(url, json=payload, headers=headers, timeout=10.0)
            if resp.status_code != 200:
                logging.getLogger("vdiagent.lark_client").error(f"Lark API Error: {resp.status_code}, Body: {resp.text}")
            return resp.json()

    async def patch_message(self, message_id: str, payload: dict) -> dict:
        token = await self.get_token()
        url = f"https://open.feishu.cn/open-apis/im/v1/messages/{message_id}"
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.patch(url, json=payload, headers=headers, timeout=10.0)
            if resp.status_code != 200:
                logging.getLogger("vdiagent.lark_client").error(f"Lark API Patch Error: {resp.status_code}, Body: {resp.text}")
            return resp.json()

class CardAwareLarkWSClient(ws.Client if ws is not None else object):
    """Lark SDK long connection client with CARD frame callback support."""

    async def _handle_data_frame(self, frame: Any):
        if not self._is_card_frame(frame):
            return await super()._handle_data_frame(frame)

        response = self._build_card_frame_response(frame)
        frame.payload = LarkJSON.marshal(response).encode("utf-8")
        await self._write_message(frame.SerializeToString())

    def _is_card_frame(self, frame: Any) -> bool:
        try:
            return self._get_header(frame, HEADER_TYPE) == LarkMessageType.CARD.value
        except Exception:
            return False

    def _build_card_frame_response(self, frame: Any) -> Any:
        response = LarkResponse(code=http.HTTPStatus.OK)
        try:
            start = int(round(time.time() * 1000))
            result = self._event_handler.do_without_validation(frame.payload)
            end = int(round(time.time() * 1000))
            header = frame.headers.add()
            header.key = HEADER_BIZ_RT
            header.value = str(end - start)
            if result is not None:
                response.data = base64.b64encode(LarkJSON.marshal(result).encode("utf-8"))
        except Exception as exc:
            logger.error("Failed to handle Lark card frame: %s", exc, exc_info=True)
            response = LarkResponse(code=http.HTTPStatus.INTERNAL_SERVER_ERROR)
        return response

    @staticmethod
    def _get_header(frame: Any, key: str) -> str:
        for header in frame.headers:
            if header.key == key:
                return header.value
        raise KeyError(key)

class LarkChannel(BaseChannel):
    def __init__(self, config: dict):
        self.app_id = config['app_id']
        self.app_secret = config['app_secret']
        self.verification_token = config.get('verification_token', "")
        self.encrypt_key = config.get('encrypt_key', "")
        self.on_event_received: Optional[Callable] = None
        self.client = LarkClient(self.app_id, self.app_secret)
        
        # Dispatcher for WebSocket events
        self.dispatcher: Optional[Any] = None
        if lark_available and EventDispatcherHandler is not None:
            try:
                self.dispatcher = (
                    EventDispatcherHandler.builder(self.verification_token, self.encrypt_key)
                    .register_p2_im_message_receive_v1(self._handle_message_v1)
                    .register_p2_card_action_trigger(self._handle_card_action)
                    .build()
                )
            except Exception as e:
                logger.error(f"Failed to build Lark EventDispatcherHandler: {e}")

    def _handle_card_action(self, data: Any) -> Any:
        """Official callback for Lark Card Action Trigger."""
        try:
            def get_val(obj, key, default=None):
                if isinstance(obj, dict):
                    return obj.get(key, default)
                return getattr(obj, key, default)

            # 彻底的用户 ID 提取逻辑
            operator_id = None
            
            # 1. 尝试从 operator 提取 (兼容对象和字典)
            op = get_val(data, 'operator') or get_val(get_val(data, 'event'), 'operator')
            if op:
                operator_id = get_val(op, 'open_id') or get_val(op, 'user_id')
            
            # 2. 尝试从 context 提取 (部分版本路径)
            if not operator_id:
                ctx = get_val(data, 'context') or get_val(get_val(data, 'event'), 'context')
                if ctx:
                    operator_id = get_val(ctx, 'open_id') or get_val(ctx, 'user_id')

            operator_id = operator_id or "unknown"
            
            # 提取交互值
            action_obj = get_val(data, 'action') or get_val(get_val(data, 'event'), 'action')
            action_value = get_val(action_obj, 'value', {})
            
            event = UnifiedEvent(
                platform=PlatformType.LARK,
                event_type=IMEventType.CALLBACK,
                user_id=operator_id,
                conversation_id="default",
                callback_key=action_value.get("action", "unknown"),
                callback_data=action_value,
                raw_payload={"sdk_event": "card_action"}
            )
            
            # 提取会话 ID 和 消息 ID
            msg_id = None
            ctx = get_val(data, 'context') or get_val(get_val(data, 'event'), 'context')
            if ctx:
                event.conversation_id = get_val(ctx, 'open_chat_id', "default")
                msg_id = get_val(ctx, 'open_message_id')
            
            event.message_id = msg_id

            if self.on_event_received:
                self.on_event_received(event)
            
            return {
                "toast": {
                    "type": "success",
                    "content": "Action received. Processing.",
                }
            }
        except Exception as e:
            logger.error(f"Error handling Lark card action: {e}", exc_info=True)
            return {
                "toast": {
                    "type": "error",
                    "content": "Action failed.",
                }
            }

    def _to_unified_event(self, message: Any, sender: Any, raw: dict) -> UnifiedEvent:
        content_str = getattr(message, 'content', "{}")
        try:
            content_json = json.loads(content_str)
            text = content_json.get("text", "")
        except:
            text = str(content_str)

        return UnifiedEvent(
            platform=PlatformType.LARK,
            event_type=IMEventType.MESSAGE,
            user_id=getattr(getattr(sender, 'sender_id', object()), 'open_id', "unknown"),
            conversation_id=getattr(message, 'chat_id', "default"),
            message_id=getattr(message, 'message_id', None),
            text=text,
            raw_payload=raw
        )

    def _handle_message_v1(self, data: P2ImMessageReceiveV1) -> None:
        """Official callback for Lark message receive event."""
        try:
            event_data = getattr(data, 'event', None)
            if not event_data:
                return

            event = self._to_unified_event(
                event_data.message,
                event_data.sender,
                {"sdk_event": "message_v1"}
            )
            
            if self.on_event_received:
                self.on_event_received(event)
        except Exception as e:
            logger.error(f"Error handling Lark message: {e}")

    async def start_listening(self, event_handler: Callable[[UnifiedEvent], Any]):
        """Starts the Lark Long Connection (WebSocket) client in a dedicated thread."""
        if not lark_available or ws is None:
            logger.error("Lark SDK WebSocket Client is not available.")
            return

        self.on_event_received = event_handler
        
        try:
            client = CardAwareLarkWSClient(
                self.app_id, 
                self.app_secret, 
                event_handler=self.dispatcher, 
                log_level=LogLevel.INFO
            )
            
            logger.info(f"Starting Lark Long Connection thread (AppID: {self.app_id})")
            
            def run_in_thread():
                # Create a completely new event loop for this thread to avoid "loop already running" error
                new_loop = asyncio.new_event_loop()
                asyncio.set_event_loop(new_loop)
                try:
                    client.start()
                except Exception as e:
                    logger.error(f"Lark WebSocket Client thread error: {e}")
                finally:
                    new_loop.close()

            # Using daemon=True so the thread dies when the main process exits
            thread = threading.Thread(target=run_in_thread, daemon=True)
            thread.start()
            
        except Exception as e:
            logger.error(f"Failed to initialize Lark WebSocket Client: {e}")

    def _format_payload(self, user_id: str, response: UnifiedResponse) -> dict:
        payload: Dict[str, Any] = {"receive_id": user_id}

        if response.response_type == ResponseType.TEXT:
            payload["msg_type"] = "text"
            payload["content"] = json.dumps({"text": response.content})
        
        elif response.response_type in [ResponseType.APPROVAL_CARD, ResponseType.TASK_CARD, ResponseType.ALERT_CARD]:
            payload["msg_type"] = "interactive"
            card = self._build_card(response)
            payload["content"] = json.dumps(card)
        
        return payload

    async def send(self, user_id: str, response: UnifiedResponse, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        try:
            payload = self._format_payload(user_id, response)
            return await self.client.post_message(payload)
        except Exception as e:
            logger.error(f"Failed to send Lark message: {e}")
            return {"error": str(e)}

    async def update(self, message_id: str, response: UnifiedResponse) -> Dict[str, Any]:
        try:
            # For patch, we only need msg_type and content
            # user_id is dummy here as it's not used by PATCH
            full_payload = self._format_payload("dummy", response)
            patch_payload = {
                "content": full_payload.get("content")
            }
            return await self.client.patch_message(message_id, patch_payload)
        except Exception as e:
            logger.error(f"Failed to update Lark message {message_id}: {e}")
            return {"error": str(e)}

    def _build_card(self, response: UnifiedResponse) -> Dict[str, Any]:
        # 默认蓝色
        template = "blue"
        
        # 根据 level 或 response_type 自动选择颜色
        if response.level:
            level_map = {
                "success": "green",
                "error": "red",
                "critical": "red",
                "warning": "orange",
                "info": "blue"
            }
            template = level_map.get(response.level, "blue")
        elif response.response_type == ResponseType.ALERT_CARD:
            template = "red"
        elif response.response_type == ResponseType.APPROVAL_CARD:
            template = "purple"
        elif response.response_type == ResponseType.TASK_CARD:
            template = "indigo"
            
        elements = [{"tag": "div", "text": {"tag": "lark_md", "content": response.content}}]
        
        if response.buttons:
            actions = []
            for btn in response.buttons:
                actions.append({
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": btn["title"]},
                    "type": "primary" if "approve" in btn["key"] else "danger",
                    "value": {"action": btn["key"], "thread_id": response.thread_id}
                })
            elements.append({"tag": "action", "actions": actions})

        return {
            "header": {"title": {"tag": "plain_text", "content": response.title or "VDI Assistant"}, "template": template},
            "elements": elements
        }
