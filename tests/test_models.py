from vdiagent.models import UnifiedEvent, PlatformType, IMEventType
import pytest
from pydantic import ValidationError

def test_unified_event_validation():
    msg = UnifiedEvent(
        platform=PlatformType.WECOM,
        event_type=IMEventType.MESSAGE,
        user_id="user123",
        conversation_id="conv456",
        text="Hello Agent",
        raw_payload={"foo": "bar"}
    )
    assert msg.user_id == "user123"
    assert msg.conversation_id == "conv456"
    assert msg.message_id is None

def test_unified_event_invalid_platform():
    with pytest.raises(ValidationError):
        UnifiedEvent(
            platform="invalid_platform",
            event_type=IMEventType.MESSAGE,
            user_id="user123",
            conversation_id="conv456",
            text="Hello Agent",
            raw_payload={"foo": "bar"}
        )
