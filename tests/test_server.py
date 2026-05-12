from fastapi.testclient import TestClient
from vdiagent.server import app

client = TestClient(app)

def test_webhook_received():
    response = client.post("/webhook", json={"task_id": "123", "status": "success"})
    assert response.status_code == 200
