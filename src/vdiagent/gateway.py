import logging
from typing import Dict, Optional, Type, Union, Any
from vdiagent.channels.base import BaseChannel
from vdiagent.models import PlatformType, UnifiedResponse

logger = logging.getLogger("vdiagent.gateway")

class IMGateway:
    def __init__(self):
        self._channels: Dict[PlatformType, BaseChannel] = {}

    def register_channel(self, platform: PlatformType, channel: BaseChannel):
        self._channels[platform] = channel
        logger.info(f"Registered channel: {platform.value}")

    def get_channel(self, platform: Union[str, PlatformType]) -> BaseChannel:
        if isinstance(platform, str):
            platform = PlatformType(platform)
        channel = self._channels.get(platform)
        if not channel:
            raise ValueError(f"No channel registered for platform: {platform}")
        return channel

    async def send_response(self, user_id: str, platform: PlatformType, response: UnifiedResponse, conversation_id: Optional[str] = None) -> Dict[str, Any]:
        try:
            channel = self.get_channel(platform)
            return await channel.send(user_id, response, conversation_id=conversation_id)
        except ValueError as e:
            logger.warning(f"Skipping response to {platform.value}: {e}")
            return {"error": str(e)}

    async def update_response(self, platform: PlatformType, message_id: str, response: UnifiedResponse):
        try:
            channel = self.get_channel(platform)
            await channel.update(message_id, response)
        except ValueError as e:
            logger.warning(f"Skipping update to {platform.value}: {e}")

gateway = IMGateway()
