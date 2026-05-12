import json

import pytest

from vdiagent.desktop_profiles import (
    build_desktop_profile_payload,
    build_payload_from_profile,
    list_profiles,
    load_profiles,
    save_profile,
)


def test_save_and_list_profiles(tmp_path, monkeypatch):
    path = tmp_path / "desktop_profiles.json"
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(path))

    save_profile("win7", {"name": "VM", "count": 1})

    assert load_profiles() == {"win7": {"name": "VM", "count": 1}}
    assert list_profiles() == [{"name": "win7", "desktopName": "VM", "imageId": "-"}]
    assert json.loads(path.read_text()) == {"win7": {"name": "VM", "count": 1}}


def test_build_desktop_profile_payload_keeps_create_fields_only():
    desktop = {
        "id": "desktop-1",
        "name": "VM_jaUmg",
        "desktopName": "VM_jaUmg",
        "count": 2,
        "imageId": "image-1",
        "iaasId": "cluster-1",
        "storageType": "LOCAL",
        "securityGroupId": "sg-1",
        "flavor": {"cpu": 2, "memory": 4},
        "disks": [{"key": "0", "size": 100}],
        "interface": [{"networkId": "net-1"}],
        "runtimeOnly": "ignored",
    }

    payload = build_desktop_profile_payload(desktop)

    assert payload == {
        "name": "VM_jaUmg",
        "desktopName": "VM_jaUmg",
        "count": 2,
        "imageId": "image-1",
        "iaasId": "cluster-1",
        "storageType": "LOCAL",
        "securityGroupId": "sg-1",
        "flavor": {"cpu": 2, "memory": 4},
        "userIds": [],
        "desktopNames": [],
        "disks": [{"key": "0", "size": 100}],
        "interface": [{"networkId": "net-1"}],
    }


def test_build_desktop_profile_payload_unwraps_get_desktop_response_data():
    desktop = {
        "requestId": "request-1",
        "data": {
            "id": "desktop-1",
            "name": "VM_jaUmg",
            "desktopName": "VM_jaUmg",
            "imageId": "image-1",
            "iaasId": "cluster-1",
            "storageType": "LOCAL",
            "securityGroupId": "sg-1",
            "disks": [{"key": "0", "size": 100}],
            "interface": [{"networkId": "net-1"}],
        },
    }

    payload = build_desktop_profile_payload(desktop)

    assert payload["name"] == "VM_jaUmg"
    assert payload["iaasId"] == "cluster-1"
    assert payload["storageType"] == "LOCAL"
    assert payload["securityGroupId"] == "sg-1"
    assert payload["disks"] == [{"key": "0", "size": 100}]
    assert payload["interface"] == [{"networkId": "net-1"}]


def test_build_desktop_profile_payload_derives_required_fields_from_nested_data():
    desktop = {
        "name": "VM_jaUmg",
        "desktopName": "VM_jaUmg",
        "image": {"id": "image-1", "name": "Ubuntu 22.04"},
        "storageType": "LOCAL",
        "cluster": {"id": "cluster-1", "name": "Cluster A"},
        "securityGroup": {"id": "sg-1", "name": "Default SG"},
        "interfaces": [{"networkId": "net-1", "subnet": {"id": "subnet-1"}}],
        "disks": [{"key": "0", "size": 100}],
    }

    payload = build_desktop_profile_payload(desktop)

    assert payload["imageId"] == "image-1"
    assert payload["iaasId"] == "cluster-1"
    assert payload["securityGroupId"] == "sg-1"
    assert payload["interface"] == [{"networkId": "net-1", "subnet": {"id": "subnet-1"}}]


def test_build_desktop_profile_payload_rejects_missing_required_fields():
    desktop = {
        "data": {
            "desktopName": "VM_jaUmg",
            "imageId": "image-1",
        }
    }

    with pytest.raises(ValueError, match="Desktop profile is missing required fields"):
        build_desktop_profile_payload(desktop)


def test_build_payload_from_profile_applies_runtime_overrides(tmp_path, monkeypatch):
    path = tmp_path / "desktop_profiles.json"
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(path))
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
            "desktopNames": ["old-name"],
        },
    )

    payload = build_payload_from_profile(
        "win7",
        count=10,
        name="WIN7",
        user_ids=["user-1"],
    )

    assert payload["count"] == 10
    assert payload["name"] == "WIN7"
    assert payload["desktopName"] == "WIN7"
    assert payload["desktopNames"] == []
    assert payload["userIds"] == ["user-1"]


def test_build_payload_from_profile_rejects_incomplete_profile(tmp_path, monkeypatch):
    path = tmp_path / "desktop_profiles.json"
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(path))
    save_profile("win7", {"desktopName": "VM", "imageId": "image-1"})

    with pytest.raises(ValueError, match="Desktop profile is missing required fields"):
        build_payload_from_profile("win7")


def test_build_payload_from_missing_profile_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("VDI_DESKTOP_PROFILES_PATH", str(tmp_path / "profiles.json"))

    with pytest.raises(ValueError, match="Desktop profile not found"):
        build_payload_from_profile("win7")
