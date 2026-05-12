import pytest
from fastapi.testclient import TestClient
from vdiagent.server import app
from unittest.mock import patch, AsyncMock

client = TestClient(app)

@pytest.mark.asyncio
async def test_alert_endpoint_routing():
    alert_data = {
        "level": "critical",
        "title": "Host Offline",
        "description": "KVM-01 is unreachable",
        "target_id": "host-kvm-01"
    }
    
    # Mock the gateway send_response
    with patch("vdiagent.gateway.gateway.send_response", new_callable=AsyncMock) as mock_send:
        # We need to make sure the channel is "registered" for the test
        from vdiagent.gateway import gateway
        from vdiagent.models import PlatformType
        from unittest.mock import MagicMock
        gateway.register_channel(PlatformType.WECOM, MagicMock())
        
        mock_send.return_value = {"status": "sent"}
        response = client.post("/alerts", json=alert_data)
        assert response.status_code == 200
        assert response.json()["status"] == "processed"
        # It will be called once for WECOM since we registered it
        mock_send.assert_called()
