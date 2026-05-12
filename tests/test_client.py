import asyncio
import json
import httpx
from typing import Dict, List

from vdiagent.client import VDIClient


def test_list_desktops_uses_post_and_auth_token_header():
    captured = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["scheme"] = request.url.scheme
        captured["host"] = request.url.host
        captured["path"] = request.url.path
        captured["auth_token"] = request.headers.get("X-Auth-Token")
        captured["json"] = request.content.decode()
        return httpx.Response(200, json=[{"id": "vm-1"}])

    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )

    desktops = asyncio.run(client.list_desktops())

    assert desktops == [{"id": "vm-1"}]
    assert client.base_url == "https://10.0.0.8:443"
    assert captured["method"] == "POST"
    assert captured["scheme"] == "https"
    assert captured["host"] == "10.0.0.8"
    assert captured["path"] == "/api/vdi-server/desktop/listDesktop"
    assert captured["auth_token"] == "secret-token"
    assert captured["json"] == "{}"


def test_401_response_message_becomes_runtime_error():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"message": "token invalid"})

    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )

    try:
        asyncio.run(client.list_desktops())
    except RuntimeError as exc:
        assert "token invalid" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError")


def test_transport_errors_become_runtime_error():
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("dns lookup failed", request=request)

    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )

    try:
        asyncio.run(client.list_desktops())
    except RuntimeError as exc:
        assert "dns lookup failed" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError")


def test_client_supports_async_context_manager_and_close():
    requests = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        return httpx.Response(200, json=[{"id": "vm-1"}])

    async def run() -> List[Dict[str, str]]:
        async with VDIClient(
            base_url="https://10.0.0.8:443",
            token="secret-token",
            transport=httpx.MockTransport(handler),
        ) as client:
            return await client.list_desktops()

    desktops = asyncio.run(run())

    assert desktops == [{"id": "vm-1"}]
    assert requests == ["/api/vdi-server/desktop/listDesktop"]

    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )

    asyncio.run(client.aclose())

    try:
        asyncio.run(client.list_desktops())
    except RuntimeError as exc:
        assert "closed" in str(exc).lower()
    else:
        raise AssertionError("Expected RuntimeError")


def test_create_desktops_maps_payload_and_endpoint():
    captured = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["body"] = request.content.decode()
        return httpx.Response(200, json={"task_id": "task-123"})

    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )

    payload = {
        "name": "VM_jaUmg",
        "vmActive": True,
        "count": 2,
        "imageId": "image-1",
        "createVmType": "SYSTEMDEFAULT",
        "flavor": {
            "cpu": 2,
            "memory": 4,
            "sockets": 1,
            "numaEnable": False,
        },
        "userIds": ["user-1"],
        "desktopNames": [],
        "iaasId": "cluster-1",
        "desktopName": "VM_jaUmg",
        "securityGroupId": "sg-1",
        "disks": [{"key": "0", "isSystem": True, "size": 100}],
        "interface": [{"networkId": "network-1"}],
    }

    result = asyncio.run(client.create_desktops(payload))

    assert result == {"task_id": "task-123"}
    assert captured["method"] == "POST"
    assert captured["path"] == "/api/vdi-server/desktop/createDesktop"
    assert json.loads(captured["body"]) == payload


def test_get_vm_status_uses_required_id_field():
    captured = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["body"] = request.content.decode()
        return httpx.Response(200, json={"id": "vm-1", "status": "running"})

    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(client.get_vm_status("vm-1"))

    assert result == {"id": "vm-1", "status": "running"}
    assert captured["method"] == "POST"
    assert captured["path"] == "/api/vdi-server/desktop/getDesktop"
    assert json.loads(captured["body"]) == {"id": "vm-1"}


def test_handle_workflow_maps_payload_and_endpoint():
    captured = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["body"] = request.content.decode()
        return httpx.Response(200, json={"result": "success"})

    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(
        client.handle_workflow(["workflow-1"], "approval", "Approved via IM card")
    )

    assert result == {"result": "success"}
    assert captured["method"] == "POST"
    assert captured["path"] == "/api/vdi-server/workflow/handleWorkflow"
    assert json.loads(captured["body"]) == {
        "workflowIds": ["workflow-1"],
        "status": "approval",
        "description": "Approved via IM card",
    }


def test_get_system_stats_uses_iaas_list_endpoint_for_cluster_info():
    captured = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["body"] = request.content.decode()
        return httpx.Response(200, json=[{"id": "cluster-1", "name": "Cluster A"}])

    client = VDIClient(
        base_url="https://10.0.0.8:443",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(client.get_system_stats())

    assert result == [{"id": "cluster-1", "name": "Cluster A"}]
    assert captured["method"] == "POST"
    assert captured["path"] == "/api/vdi-server/iaas/listIaas"
    assert captured["body"] == "{}"
