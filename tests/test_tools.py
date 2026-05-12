import asyncio

import pytest

import vdiagent.client_provider as client_provider
from vdiagent.desktop_profiles import load_profiles, save_profile
import vdiagent.tools as tools


class FakeClient:
    def __init__(self):
        self.calls = []

    async def create_desktops(self, payload):
        self.calls.append(("create_desktops", payload))
        return {"task_id": "task-123", "status": "pending"}

    async def bind_user_to_desktop(self, user_id, desktop_id):
        self.calls.append(("bind_user_to_desktop", user_id, desktop_id))
        return {"status": "success", "user": user_id, "desktop": desktop_id}

    async def list_users(self):
        self.calls.append(("list_users",))
        return [{"id": "user-1", "name": "Admin"}]

    async def list_desktops(self):
        self.calls.append(("list_desktops",))
        return [{"id": "vm-1", "name": "Desktop 1", "status": "running"}]

    async def get_vm_status(self, desktop_id):
        self.calls.append(("get_vm_status", desktop_id))
        return {
            "id": desktop_id,
            "name": "Desktop 1",
            "desktopName": "Desktop 1",
            "status": "running",
            "spice_port": 5900,
            "imageId": "image-1",
            "iaasId": "cluster-1",
            "storageType": "LOCAL",
            "securityGroupId": "sg-1",
            "flavor": {"cpu": 2, "memory": 4},
            "disks": [{"key": "0", "isSystem": True, "size": 100}],
            "interface": [{"networkId": "network-1"}],
        }

    async def restart_vm(self, desktop_id):
        self.calls.append(("restart_vm", desktop_id))
        return {"id": desktop_id, "action": "restart", "status": "pending"}

    async def get_system_stats(self):
        self.calls.append(("get_system_stats",))
        return [
            {"id": "cluster-1", "name": "Cluster A", "status": "online"},
            {"id": "cluster-2", "name": "Cluster B", "status": "maintenance"},
        ]


def test_get_vdi_client_uses_env_and_caches_singleton(monkeypatch):
    created = []

    class FakeVDIClient:
        def __init__(self, base_url, token, verify):
            created.append((base_url, token, verify))
            self.base_url = base_url
            self.token = token
            self.verify = verify
            self._closed = False

    monkeypatch.setattr(client_provider, "VDIClient", FakeVDIClient)
    client_provider.reset_vdi_client()
    monkeypatch.setenv("VDI_BASE_URL", "https://vdi.example")
    monkeypatch.setenv("VDI_AUTH_TOKEN", "secret-token")
    monkeypatch.setenv("VDI_TLS_VERIFY", "false")

    first = client_provider.get_vdi_client()
    second = client_provider.get_vdi_client()

    assert first is second
    assert created == [("https://vdi.example", "secret-token", False)]
    assert first.verify is False


def test_get_vdi_client_rebuilds_closed_client(monkeypatch):
    created = []

    class FakeVDIClient:
        def __init__(self, base_url, token, verify):
            created.append((base_url, token, verify))
            self._closed = False

    monkeypatch.setattr(client_provider, "VDIClient", FakeVDIClient)
    client_provider.reset_vdi_client()
    monkeypatch.setenv("VDI_BASE_URL", "https://vdi.example")
    monkeypatch.setenv("VDI_AUTH_TOKEN", "secret-token")
    monkeypatch.setenv("VDI_TLS_VERIFY", "true")

    first = client_provider.get_vdi_client()
    first._closed = True

    second = client_provider.get_vdi_client()

    assert first is not second
    assert created == [
        ("https://vdi.example", "secret-token", True),
        ("https://vdi.example", "secret-token", True),
    ]


def test_get_vdi_client_requires_base_url(monkeypatch):
    client_provider.reset_vdi_client()
    monkeypatch.delenv("VDI_BASE_URL", raising=False)
    monkeypatch.setenv("VDI_AUTH_TOKEN", "secret-token")
    monkeypatch.delenv("VDI_TLS_VERIFY", raising=False)

    with pytest.raises(RuntimeError, match="VDI_BASE_URL must be set"):
        client_provider.get_vdi_client()


def test_get_vdi_client_requires_auth_token(monkeypatch):
    client_provider.reset_vdi_client()
    monkeypatch.setenv("VDI_BASE_URL", "https://vdi.example")
    monkeypatch.delenv("VDI_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("VDI_TLS_VERIFY", raising=False)

    with pytest.raises(RuntimeError, match="VDI_AUTH_TOKEN must be set"):
        client_provider.get_vdi_client()


def test_tools_use_vdi_client_provider(monkeypatch):
    client = FakeClient()
    provider_calls = []

    def fake_get_vdi_client():
        provider_calls.append("called")
        return client

    monkeypatch.setattr(tools, "get_vdi_client", fake_get_vdi_client)

    create_payload = {
        "name": "VM_jaUmg",
        "vmActive": True,
        "count": 2,
        "imageId": "image-1",
        "createVmType": "SYSTEMDEFAULT",
        "flavor": {"cpu": 2, "memory": 4, "sockets": 1, "numaEnable": False},
        "userIds": ["user-1"],
        "desktopNames": [],
        "iaasId": "cluster-1",
        "storageType": "LOCAL",
        "desktopName": "VM_jaUmg",
        "securityGroupId": "sg-1",
        "disks": [{"key": "0", "isSystem": True, "size": 100}],
        "interface": [{"networkId": "network-1"}],
    }

    result = asyncio.run(tools.provision_desktops.ainvoke({"payload": create_payload}))
    assert result == {"task_id": "task-123", "status": "pending"}

    result = asyncio.run(tools.bind_user.ainvoke({"user_id": "user-9", "desktop_id": "vm-9"}))
    assert result == {"status": "success", "user": "user-9", "desktop": "vm-9"}

    result = asyncio.run(tools.list_vdi_users.ainvoke({}))
    assert result == [{"id": "user-1", "name": "Admin"}]

    result = asyncio.run(tools.list_vdi_desktops.ainvoke({}))
    assert result == [{"id": "vm-1", "name": "Desktop 1", "status": "running"}]

    result = asyncio.run(tools.check_desktop_status.ainvoke({"desktop_id": "vm-9"}))
    assert result["id"] == "vm-9"
    assert result["status"] == "running"
    assert result["spice_port"] == 5900

    result = asyncio.run(tools.reboot_desktop.ainvoke({"desktop_id": "vm-9"}))
    assert result == {"id": "vm-9", "action": "restart", "status": "pending"}

    assert provider_calls == [
        "called",
        "called",
        "called",
        "called",
        "called",
        "called",
    ]
    assert client.calls == [
        ("create_desktops", create_payload),
        ("bind_user_to_desktop", "user-9", "vm-9"),
        ("list_users",),
        ("list_desktops",),
        ("get_vm_status", "vm-9"),
        ("restart_vm", "vm-9"),
    ]


def test_provision_desktops_rejects_incomplete_direct_payload(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(tools, "get_vdi_client", lambda: client)

    with pytest.raises(ValueError, match="Desktop profile is missing required fields"):
        asyncio.run(tools.provision_desktops.ainvoke({"payload": {"count": 10}}))

    assert client.calls == []


def test_provision_desktops_missing_profile_does_not_create_client(monkeypatch, tmp_path):
    client_calls = []
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(tmp_path / "profiles.json"))
    monkeypatch.setattr(tools, "get_vdi_client", lambda: client_calls.append("called"))

    with pytest.raises(ValueError, match="Desktop profile not found: ubuntu22.04"):
        asyncio.run(tools.provision_desktops.ainvoke({"profile": "ubuntu22.04", "count": 1}))

    assert client_calls == []


def test_inspect_system_preserves_report_format(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(tools, "get_vdi_client", lambda: client)
    monkeypatch.setattr(
        tools,
        "get_i18n_text",
        lambda key: {
            "report_title": "# VDI System Report",
            "report_clusters": "Clusters",
        }[key],
    )

    result = asyncio.run(tools.inspect_system.ainvoke({}))

    assert result == (
        "# VDI System Report\n\n"
        "Clusters\n"
        "- Cluster A: online\n"
        "- Cluster B: maintenance"
    )


def test_save_desktop_profile_from_desktop_name(monkeypatch, tmp_path):
    client = FakeClient()
    monkeypatch.setattr(tools, "get_vdi_client", lambda: client)
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(tmp_path / "profiles.json"))

    result = asyncio.run(
        tools.save_desktop_profile.ainvoke(
            {"profile_name": "win7", "desktop_name": "Desktop 1"}
        )
    )

    assert result["profile"] == "win7"
    assert result["payload"]["imageId"] == "image-1"
    assert load_profiles()["win7"]["desktopName"] == "Desktop 1"
    assert client.calls == [
        ("list_desktops",),
        ("get_vm_status", "vm-1"),
    ]


def test_save_desktop_profile_merges_list_row_when_detail_is_incomplete(monkeypatch, tmp_path):
    class IncompleteDetailClient(FakeClient):
        async def list_desktops(self):
            self.calls.append(("list_desktops",))
            return {
                "data": {
                    "results": [
                        {
                            "id": "vm-1",
                            "name": "Desktop 1",
                            "iaasId": "cluster-1",
                            "securityGroupId": "sg-1",
                            "interface": [{"networkId": "network-1"}],
                        }
                    ]
                }
            }

        async def get_vm_status(self, desktop_id):
            self.calls.append(("get_vm_status", desktop_id))
            return {
                "data": {
                    "id": desktop_id,
                    "name": "Desktop 1",
                    "desktopName": "Desktop 1",
                    "imageId": "image-1",
                    "storageType": "LOCAL",
                    "disks": [{"key": "0", "isSystem": True, "size": 100}],
                }
            }

    client = IncompleteDetailClient()
    monkeypatch.setattr(tools, "get_vdi_client", lambda: client)
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(tmp_path / "profiles.json"))

    result = asyncio.run(
        tools.save_desktop_profile.ainvoke(
            {"profile_name": "win7", "desktop_name": "Desktop 1"}
        )
    )

    assert result["payload"]["iaasId"] == "cluster-1"
    assert result["payload"]["securityGroupId"] == "sg-1"
    assert result["payload"]["interface"] == [{"networkId": "network-1"}]


def test_find_desktop_id_matches_wrapped_resource_name_by_prefix():
    desktops = {
        "data": {
            "records": [
                {"resourceId": "vm-1", "resourceName": "ycm-win7-001"},
                {"resourceId": "vm-2", "resourceName": "ops-linux-001"},
            ]
        }
    }

    assert tools._find_desktop_id(desktops, "ycm-win7") == "vm-1"


def test_find_desktop_id_matches_list_desktop_results_shape():
    desktops = {
        "requestId": "",
        "data": {
            "pageNumber": 1,
            "pageSize": 20,
            "totalCount": 13,
            "results": [
                {"id": "vm-1", "name": "ycm-win7-001"},
                {"id": "vm-2", "name": "ops-linux-001"},
            ],
        },
    }

    assert tools._find_desktop_id(desktops, "ycm-win7") == "vm-1"


def test_find_desktop_id_reports_multiple_partial_matches():
    desktops = [
        {"id": "vm-1", "name": "ycm-win7-001"},
        {"id": "vm-2", "name": "ycm-win7-002"},
    ]

    with pytest.raises(ValueError, match="Multiple desktops match"):
        tools._find_desktop_id(desktops, "ycm-win7")


def test_find_desktop_id_reports_available_desktops():
    desktops = [{"id": "vm-1", "name": "Desktop 1"}]

    with pytest.raises(ValueError, match="Available desktops: Desktop 1"):
        tools._find_desktop_id(desktops, "missing")


def test_list_desktop_profiles_tool(monkeypatch, tmp_path):
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(tmp_path / "profiles.json"))
    save_profile("win7", {"desktopName": "Desktop 1", "imageId": "image-1"})

    result = asyncio.run(tools.list_desktop_profiles.ainvoke({}))

    assert result == [
        {"name": "win7", "desktopName": "Desktop 1", "imageId": "image-1"}
    ]


def test_provision_desktops_can_use_saved_profile(monkeypatch, tmp_path):
    client = FakeClient()
    monkeypatch.setattr(tools, "get_vdi_client", lambda: client)
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(tmp_path / "profiles.json"))
    save_profile(
        "win7",
        {
            "name": "VM",
            "desktopName": "VM",
            "count": 1,
            "imageId": "image-1",
            "iaasId": "cluster-1",
            "storageType": "LOCAL",
            "securityGroupId": "sg-1",
            "disks": [{"key": "0", "size": 100}],
            "interface": [{"networkId": "net-1"}],
            "userIds": [],
            "desktopNames": [],
        },
    )

    result = asyncio.run(
        tools.provision_desktops.ainvoke(
            {"profile": "win7", "count": 10, "name": "WIN7"}
        )
    )

    assert result == {"task_id": "task-123", "status": "pending"}
    assert client.calls == [
        (
            "create_desktops",
            {
                "name": "WIN7",
                "desktopName": "WIN7",
                "count": 10,
                "imageId": "image-1",
                "iaasId": "cluster-1",
                "storageType": "LOCAL",
                "securityGroupId": "sg-1",
                "disks": [{"key": "0", "size": 100}],
                "interface": [{"networkId": "net-1"}],
                "userIds": [],
                "desktopNames": [],
            },
        )
    ]


def test_tool_metadata():
    assert tools.provision_desktops.name == "provision_desktops"
    assert "saved desktop profile" in tools.provision_desktops.description
    assert tools.list_vdi_desktops.name == "list_vdi_desktops"
    assert "cloud desktops" in tools.list_vdi_desktops.description
    assert tools.save_desktop_profile.name == "save_desktop_profile"
    assert tools.list_desktop_profiles.name == "list_desktop_profiles"
