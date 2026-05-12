from enum import Enum
from typing import Dict, Any, Optional, List, Union
from datetime import datetime
from pydantic import BaseModel

class PlatformType(str, Enum):
    WECOM = "wecom"
    DINGTALK = "dingtalk"
    LARK = "lark"
    WEB = "web"

class IMEventType(str, Enum):
    MESSAGE = "message"    # Standard text/voice message
    CALLBACK = "callback"  # Button click / Interaction
    CHALLENGE = "challenge" # URL Verification (Lark/WeCom)

class UnifiedEvent(BaseModel):
    platform: PlatformType
    event_type: IMEventType
    user_id: str
    conversation_id: str
    message_id: Optional[str] = None
    text: Optional[str] = None
    audio_bytes: Optional[bytes] = None
    callback_key: Optional[str] = None # For button clicks
    callback_data: Optional[Dict[str, Any]] = None
    raw_payload: Dict[str, Any]

class ResponseType(str, Enum):
    TEXT = "text"
    MARKDOWN = "markdown"
    APPROVAL_CARD = "approval_card"
    TASK_CARD = "task_card"
    ALERT_CARD = "alert_card"

class UnifiedResponse(BaseModel):
    response_type: ResponseType
    title: Optional[str] = None
    content: str
    level: Optional[str] = None # "info", "warning", "critical"
    message_id: Optional[str] = None
    target_id: Optional[str] = None
    thread_id: Optional[str] = None # For mapping back to agent thread
    buttons: Optional[List[Dict[str, str]]] = None # [{"title": "...", "key": "..."}]

class AlertPayload(BaseModel):
    level: str  # "warning" or "critical"
    title: str
    description: str
    target_id: str
    admin_ids: Optional[List[str]] = None

class SessionInfo(BaseModel):
    thread_id: str
    user_id: str
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class WebMessage(BaseModel):
    role: str # "user" or "assistant"
    content: str
    timestamp: datetime
