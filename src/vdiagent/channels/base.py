from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Union, Callable
from vdiagent.models import UnifiedEvent, UnifiedResponse

class BaseChannel(ABC):
    @abstractmethod
    async def send(self, user_id: str, response: UnifiedResponse, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        """Orchestrates outgoing message conversion and transmission."""
        pass

    async def update(self, message_id: str, response: UnifiedResponse) -> Dict[str, Any]:
        """Updates an existing message if supported by the platform."""
        return {"status": "skipped", "reason": "update_not_supported"}

    @abstractmethod
    async def start_listening(self, event_handler: Callable[[UnifiedEvent], Any]):
        """Starts the platform-specific long connection (WebSocket/Stream Mode)."""
        pass
