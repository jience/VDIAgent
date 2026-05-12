import copy
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_PROFILE_PATH = "config/desktop_profiles.json"

CREATE_DESKTOP_FIELDS = {
    "name",
    "vmActive",
    "count",
    "imageId",
    "createVmType",
    "flavor",
    "userIds",
    "desktopNames",
    "isMemMonopoly",
    "currentNet",
    "cluster",
    "image",
    "securityGroup",
    "storageType",
    "ipAddressType",
    "imageType",
    "storageLocationId",
    "compatibilityMode",
    "iaasId",
    "type",
    "capacity",
    "desktopName",
    "securityGroupId",
    "busType",
    "clock",
    "audioType",
    "videoModel",
    "nicType",
    "cpuMode",
    "vmHaEnable",
    "protectEnable",
    "balloonSwitch",
    "exactClock",
    "kvmHidden",
    "vtpmEnable",
    "disks",
    "os",
    "password",
    "script",
    "interface",
    "displayNumber",
}

REQUIRED_CREATE_DESKTOP_FIELDS = {
    "iaasId",
    "imageId",
    "name",
    "storageType",
    "disks",
    "interface",
    "securityGroupId",
}


def get_profiles_path() -> Path:
    return Path(os.getenv("VDI_DESKTOP_PROFILES_PATH", DEFAULT_PROFILE_PATH))


def load_profiles() -> Dict[str, Dict[str, Any]]:
    path = get_profiles_path()
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    if not isinstance(data, dict):
        raise ValueError("Desktop profiles file must contain a JSON object")
    return data


def save_profile(name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    profile_name = _normalize_profile_name(name)
    profiles = load_profiles()
    profiles[profile_name] = copy.deepcopy(payload)
    path = get_profiles_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fp:
        json.dump(profiles, fp, ensure_ascii=False, indent=2, sort_keys=True)
        fp.write("\n")
    return profiles[profile_name]


def list_profiles() -> List[Dict[str, str]]:
    return [
        {
            "name": name,
            "desktopName": str(payload.get("desktopName") or payload.get("name") or "-"),
            "imageId": str(payload.get("imageId") or "-"),
        }
        for name, payload in sorted(load_profiles().items())
    ]


def build_desktop_profile_payload(
    desktop: Dict[str, Any],
    fallback: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    desktop = _merge_desktop_data(desktop, fallback)
    payload = {
        key: copy.deepcopy(value)
        for key, value in desktop.items()
        if key in CREATE_DESKTOP_FIELDS
    }
    _derive_create_fields(payload, desktop)
    payload.setdefault("count", 1)
    payload.setdefault("desktopNames", [])
    payload.setdefault("userIds", [])
    validate_create_desktop_payload(payload)
    return payload


def build_payload_from_profile(
    profile: str,
    count: Optional[int] = None,
    name: Optional[str] = None,
    user_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    profile_name = _normalize_profile_name(profile)
    profiles = load_profiles()
    if profile_name not in profiles:
        raise ValueError(f"Desktop profile not found: {profile_name}")

    payload = copy.deepcopy(profiles[profile_name])
    if count is not None:
        payload["count"] = count
    if name:
        payload["name"] = name
        payload["desktopName"] = name
        payload["desktopNames"] = []
    if user_ids is not None:
        payload["userIds"] = user_ids
    validate_create_desktop_payload(payload)
    return payload


def validate_create_desktop_payload(payload: Dict[str, Any]) -> None:
    missing = [
        field
        for field in sorted(REQUIRED_CREATE_DESKTOP_FIELDS)
        if _is_missing_required_value(payload.get(field))
    ]
    if missing:
        raise ValueError(
            "Desktop profile is missing required fields: "
            + ", ".join(missing)
            + ". Re-save the profile from a complete existing desktop."
        )


def _unwrap_platform_data(payload: Dict[str, Any]) -> Dict[str, Any]:
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        return payload["data"]
    return payload


def _merge_desktop_data(
    desktop: Dict[str, Any],
    fallback: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    merged = copy.deepcopy(_unwrap_platform_data(fallback or {}))
    for key, value in _unwrap_platform_data(desktop).items():
        if not _is_missing_required_value(value):
            merged[key] = copy.deepcopy(value)
    return merged


def _derive_create_fields(payload: Dict[str, Any], desktop: Dict[str, Any]) -> None:
    if _is_missing_required_value(payload.get("name")) and desktop.get("desktopName"):
        payload["name"] = copy.deepcopy(desktop["desktopName"])
    if _is_missing_required_value(payload.get("desktopName")) and payload.get("name"):
        payload["desktopName"] = copy.deepcopy(payload["name"])

    if _is_missing_required_value(payload.get("imageId")):
        image_id = _first_nested_id(desktop, ("image",))
        if image_id:
            payload["imageId"] = image_id

    if _is_missing_required_value(payload.get("iaasId")):
        iaas_id = _first_nested_id(
            desktop,
            ("iaas",),
            ("cluster",),
            ("image", "iaas"),
            ("securityGroup", "iaas"),
        )
        if iaas_id:
            payload["iaasId"] = iaas_id

    if _is_missing_required_value(payload.get("securityGroupId")):
        security_group_id = _first_nested_id(desktop, ("securityGroup",))
        if not security_group_id:
            security_group_id = _first_list_value(
                desktop,
                ("interface", "interfaces", "networkInterfaces", "nics", "networks"),
                "securityGroupId",
            )
        if security_group_id:
            payload["securityGroupId"] = security_group_id

    if _is_missing_required_value(payload.get("interface")):
        interface = _first_desktop_value(
            desktop,
            ("interface", "interfaces", "networkInterfaces", "nics", "networks"),
        )
        if interface:
            payload["interface"] = copy.deepcopy(interface if isinstance(interface, list) else [interface])


def _first_nested_id(desktop: Dict[str, Any], *paths: tuple[str, ...]) -> Optional[str]:
    for path in paths:
        value: Any = desktop
        for key in path:
            if not isinstance(value, dict):
                value = None
                break
            value = value.get(key)
        if isinstance(value, dict):
            nested_id = value.get("id") or value.get("value") or value.get("key")
            if nested_id:
                return str(nested_id)
    return None


def _first_desktop_value(desktop: Dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        value = desktop.get(key)
        if not _is_missing_required_value(value):
            return value
    return None


def _first_list_value(
    desktop: Dict[str, Any],
    keys: tuple[str, ...],
    field: str,
) -> Optional[str]:
    value = _first_desktop_value(desktop, keys)
    if isinstance(value, dict):
        result = value.get(field)
        return str(result) if result else None
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and item.get(field):
                return str(item[field])
    return None


def _is_missing_required_value(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _normalize_profile_name(name: str) -> str:
    normalized = str(name or "").strip().lower()
    if not normalized:
        raise ValueError("Desktop profile name is required")
    return normalized
