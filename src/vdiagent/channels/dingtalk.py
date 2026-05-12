import json
import logging
import asyncio
import httpx
import time
from typing import Any, Dict, Optional, Callable
from vdiagent.channels.base import BaseChannel
from vdiagent.models import UnifiedEvent, IMEventType, PlatformType, UnifiedResponse, ResponseType
from vdiagent.i18n import get_i18n_text

# Conditional Import for DingTalk Stream SDK
try:
    from dingtalk_stream import DingTalkStreamClient, Credential, ChatbotHandler, CallbackMessage, ChatbotMessage, CallbackHandler
except ImportError:
    DingTalkStreamClient = None

logger = logging.getLogger("vdiagent.channels.dingtalk")

class DingTalkClient:
    """专职于钉钉 Outbound (HTTP REST API) 的客户端"""
    def __init__(self, app_key: str, app_secret: str, robot_code: str):
        self.app_key = app_key
        self.app_secret = app_secret
        self.robot_code = robot_code
        self._token = None
        self._token_expires = 0

    async def get_token(self) -> str:
        if self._token and time.time() < self._token_expires:
            return self._token
        
        url = f"https://oapi.dingtalk.com/gettoken?appkey={self.app_key}&appsecret={self.app_secret}"
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.get(url, timeout=10.0)
            data = resp.json()
            if data.get("errcode") != 0:
                raise Exception(f"Failed to get DingTalk token: {data.get('errmsg')}")
            self._token = data['access_token']
            # DingTalk token usually lasts 7200s
            self._token_expires = time.time() + 7200 - 300
            return self._token

    async def post_message(self, user_id: str, response: UnifiedResponse) -> dict:
        token = await self.get_token()
        url = "https://api.dingtalk.com/v1.0/robot/oToMessages/batchSend"
        headers = {"x-acs-dingtalk-access-token": token}
        
        payload: Dict[str, Any] = {
            "robotCode": self.robot_code,
            "userIds": [user_id],
        }

        if response.response_type == ResponseType.TEXT:
            payload["msgKey"] = "sampleText"
            payload["msgParam"] = json.dumps({"content": response.content})
        else:
            # ActionCard
            btns = []
            if response.buttons:
                for btn in response.buttons:
                    btns.append({
                        "title": btn["title"],
                        # Note: In a real production env, this URL should be a real callback endpoint or handle via Stream
                        "actionURL": f"https://vdi.example.com/callback?platform=dingtalk&key={btn['key']}&thread_id={response.thread_id}"
                    })
            
            msg_param = {
                "title": response.title or "VDI Assistant",
                "text": f"### {response.title}\n\n{response.content}",
                "btns": btns
            }
            payload["msgKey"] = "sampleActionCard"
            payload["msgParam"] = json.dumps(msg_param)
            
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.post(url, json=payload, headers=headers, timeout=10.0)
            if resp.status_code != 200:
                logger.error(f"DingTalk API Error: {resp.status_code}, Body: {resp.text}")
            return resp.json()

class DingTalkChannel(BaseChannel):
    def __init__(self, config: dict):
        self.app_key = config['app_key']
        self.app_secret = config['app_secret']
        self.robot_code = config.get('robot_code')
        self.client = DingTalkClient(self.app_key, self.app_secret, self.robot_code)
        self.on_event_received: Optional[Callable] = None

    class _ChatbotHandler(ChatbotHandler):
        def __init__(self, channel: 'DingTalkChannel'):
            super().__init__()
            self.channel = channel

        async def process(self, callback: CallbackMessage):
            incoming_message = ChatbotMessage.from_dict(callback.data)
            logger.info(f"DingTalk WS: Received message from {incoming_message.sender_id}")
            
            event = UnifiedEvent(
                platform=PlatformType.DINGTALK,
                event_type=IMEventType.MESSAGE,
                user_id=incoming_message.sender_id,
                conversation_id=incoming_message.conversation_id or "default",
                message_id=incoming_message.msg_id,
                text=incoming_message.text.content.strip() if incoming_message.text else "",
                raw_payload=callback.data
            )
            
            if self.channel.on_event_received:
                self.channel.on_event_received(event)
            
            return "ok"

    class _CardHandler(CallbackHandler):
        def __init__(self, channel: 'DingTalkChannel'):
            super().__init__()
            self.channel = channel

        async def process(self, callback: CallbackMessage):
            data = json.loads(callback.data) if isinstance(callback.data, str) else callback.data
            logger.info(f"DingTalk WS: Received card interaction: {data.get('action_key')}")
            
            event = UnifiedEvent(
                platform=PlatformType.DINGTALK,
                event_type=IMEventType.CALLBACK,
                user_id=data.get("out_track_id", "unknown"),
                conversation_id=data.get("conversation_id", "default"),
                callback_key=data.get("action_key"),
                callback_data=data,
                raw_payload=data
            )
            
            if self.channel.on_event_received:
                self.channel.on_event_received(event)
            
            return "ok"

    async def start_listening(self, event_handler: Callable[[UnifiedEvent], Any]):
        """Starts the DingTalk Stream Mode client."""
        if not DingTalkStreamClient:
            logger.error("dingtalk-stream not installed.")
            return

        self.on_event_received = event_handler
        
        credential = Credential(self.app_key, self.app_secret)
        client = DingTalkStreamClient(credential)
        client.register_callback_handler(self._ChatbotHandler(self))
        client.register_callback_handler(self._CardHandler(self))
        
        logger.info(f"Starting DingTalk Stream Client for App: {self.app_key}")
        # Run in background
        asyncio.create_task(client.start_forever())

    async def send(self, user_id: str, response: UnifiedResponse, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        """Sends a response back to DingTalk using the internal client."""
        return await self.client.post_message(user_id, response)
