import json
import logging
import asyncio
import httpx
import time
from typing import Any, Dict, Optional, Callable
from vdiagent.channels.base import BaseChannel
from vdiagent.models import UnifiedEvent, IMEventType, PlatformType, UnifiedResponse, ResponseType
from vdiagent.i18n import get_i18n_text

# Conditional Import for WeCom AI Bot SDK
try:
    from wecom_aibot_sdk import WSClient, generate_req_id
except ImportError:
    WSClient = None

logger = logging.getLogger("vdiagent.channels.wecom")

class WeComClient:
    """专职于企业微信 Outbound (HTTP REST API) 的客户端"""
    def __init__(self, corp_id: str, secret: str, agent_id: str):
        self.corp_id = corp_id
        self.secret = secret
        self.agent_id = agent_id
        self._token = None
        self._token_expires = 0

    async def get_token(self) -> str:
        if self._token and time.time() < self._token_expires:
            return self._token
        
        url = f"https://qyapi.weixin.qq.com/cgi-bin/gettoken?corpid={self.corp_id}&corpsecret={self.secret}"
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.get(url, timeout=10.0)
            data = resp.json()
            if data.get("errcode") != 0:
                raise Exception(f"Failed to get WeCom token: {data.get('errmsg')}")
            self._token = data['access_token']
            # WeCom token usually lasts 7200s
            self._token_expires = time.time() + 7200 - 300
            return self._token

    async def post_message(self, user_id: str, response: UnifiedResponse) -> dict:
        token = await self.get_token()
        url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}"
        
        payload: Dict[str, Any] = {
            "touser": user_id,
            "agentid": self.agent_id,
        }

        if response.response_type == ResponseType.TEXT:
            payload["msgtype"] = "text"
            payload["text"] = {"content": response.content}
        elif response.response_type in [ResponseType.APPROVAL_CARD, ResponseType.TASK_CARD]:
            payload["msgtype"] = "template_card"
            payload["template_card"] = self._build_template_card(response)
        else:
            payload["msgtype"] = "markdown"
            payload["markdown"] = {"content": response.content}

        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.post(url, json=payload, timeout=10.0)
            if resp.status_code != 200:
                logger.error(f"WeCom API Error: {resp.status_code}, Body: {resp.text}")
            return resp.json()

    def _build_template_card(self, response: UnifiedResponse) -> Dict[str, Any]:
        buttons = []
        if response.buttons:
            for btn in response.buttons:
                callback_key = btn["key"]
                if response.thread_id:
                    callback_key = f"{callback_key}|{response.thread_id}"
                buttons.append({
                    "text": btn["title"],
                    "style": 1 if "approve" in btn["key"] else 2,
                    "key": callback_key
                })

        sub_title = "Action Required"
        if response.response_type == ResponseType.ALERT_CARD:
            sub_title = "告警通知"
        elif response.response_type == ResponseType.TASK_CARD and not response.buttons:
            sub_title = "工单通知"
        elif response.response_type in [ResponseType.APPROVAL_CARD, ResponseType.TASK_CARD]:
            sub_title = "审批待处理"
                
        return {
            "card_type": "button_interaction",
            "main_title": {"title": response.title or "VDI Approval"},
            "sub_title_text": sub_title,
            "quote_area": {"quote_text": response.content},
            "button_list": buttons
        }

class WeComChannel(BaseChannel):
    def __init__(self, config: dict):
        self.bot_id = config.get('bot_id')
        self.secret = config.get('secret')
        self.corp_id = config.get('corp_id')
        self.agent_id = config.get('agent_id')
        self.client = WeComClient(self.corp_id, self.secret, self.agent_id)
        self.on_event_received: Optional[Callable] = None

    async def start_listening(self, event_handler: Callable[[UnifiedEvent], Any]):
        """Starts the WeCom Long Connection (WebSocket) client."""
        if not WSClient:
            logger.error("wecom-aibot-sdk-python not installed.")
            return

        if not self.bot_id or not self.secret:
            logger.error("WeCom Bot ID or Secret missing for WS.")
            return

        self.on_event_received = event_handler
        
        client = WSClient({
            "bot_id": self.bot_id,
            "secret": self.secret,
        })

        @client.on("message.text")
        async def on_text(frame):
            content = frame.body.get("text", {}).get("content", "")
            user_id = frame.body.get("sender", {}).get("userid", "unknown")
            logger.info(f"WeCom WS: Received message from {user_id}")
            
            event = UnifiedEvent(
                platform=PlatformType.WECOM,
                event_type=IMEventType.MESSAGE,
                user_id=user_id,
                conversation_id=frame.body.get("chatid", "default"),
                text=content,
                raw_payload=frame.body
            )
            
            if self.on_event_received:
                self.on_event_received(event)

        @client.on("message.click")
        async def on_click(frame):
            user_id = frame.body.get("sender", {}).get("userid", "unknown")
            callback_key = frame.body.get("click", {}).get("key", "")
            logger.info(f"WeCom WS: Received click from {user_id}: {callback_key}")
            
            # Key format is "key|thread_id" for agent approvals. Platform workflow keys do not carry thread ids.
            key = callback_key
            if "|" in callback_key:
                key = callback_key.split("|", 1)[0]

            event = UnifiedEvent(
                platform=PlatformType.WECOM,
                event_type=IMEventType.CALLBACK,
                user_id=user_id,
                conversation_id=frame.body.get("chatid", "default"),
                callback_key=key,
                callback_data=frame.body,
                raw_payload=frame.body
            )
            
            if self.on_event_received:
                self.on_event_received(event)

        logger.info(f"Starting WeCom WS Client for Bot: {self.bot_id}")
        asyncio.create_task(client.connect_async())

    async def send(self, user_id: str, response: UnifiedResponse, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        """Sends a response back to WeCom using the internal client."""
        return await self.client.post_message(user_id, response)
