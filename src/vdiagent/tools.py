from typing import Optional

from langchain.tools import tool
from vdiagent.client_provider import get_vdi_client
from vdiagent.desktop_profiles import (
    build_desktop_profile_payload,
    build_payload_from_profile,
    list_profiles,
    save_profile,
    validate_create_desktop_payload,
)
from vdiagent.i18n import get_i18n_text

@tool
async def provision_desktops(
    payload: Optional[dict] = None,
    profile: Optional[str] = None,
    count: Optional[int] = None,
    name: Optional[str] = None,
    user_ids: Optional[list[str]] = None,
):
    """Creates cloud desktops using either a full createDesktop payload or a saved desktop profile."""
    if profile:
        payload = build_payload_from_profile(
            profile,
            count=count,
            name=name,
            user_ids=user_ids,
        )
    if not payload:
        raise ValueError("Either payload or profile is required")
    validate_create_desktop_payload(payload)
    client = get_vdi_client()
    return await client.create_desktops(payload)

@tool
async def save_desktop_profile(
    profile_name: str,
    desktop_id: Optional[str] = None,
    desktop_name: Optional[str] = None,
):
    """Saves a reusable desktop creation profile from an existing desktop."""
    client = get_vdi_client()
    selected_desktop_id = desktop_id
    selected_desktop = None
    if not selected_desktop_id and desktop_name:
        selected_desktop = _find_desktop(await client.list_desktops(), desktop_name)
        selected_desktop_id = _get_desktop_id(selected_desktop)
    if not selected_desktop_id:
        raise ValueError("desktop_id or desktop_name is required")

    desktop = await client.get_vm_status(selected_desktop_id)
    payload = build_desktop_profile_payload(desktop, fallback=selected_desktop)
    saved = save_profile(profile_name, payload)
    return {"profile": profile_name.strip().lower(), "payload": saved}

@tool
async def list_desktop_profiles():
    """Lists saved desktop creation profiles."""
    return list_profiles()

@tool
async def bind_user(user_id: str, desktop_id: str):
    """Binds a user to a specific cloud desktop."""
    client = get_vdi_client()
    return await client.bind_user_to_desktop(user_id, desktop_id)

@tool
async def list_vdi_users():
    """Returns a list of all VDI users."""
    client = get_vdi_client()
    return await client.list_users()

@tool
async def list_vdi_desktops():
    """Returns a list of all cloud desktops."""
    client = get_vdi_client()
    return await client.list_desktops()

@tool
async def check_desktop_status(desktop_id: str):
    """Checks the current status and SPICE config of a desktop."""
    client = get_vdi_client()
    return await client.get_vm_status(desktop_id)

@tool
async def reboot_desktop(desktop_id: str):
    """Reboots a specific cloud desktop."""
    client = get_vdi_client()
    return await client.restart_vm(desktop_id)

@tool
async def inspect_system():
    """Lists VDI cluster information and returns a summary."""
    client = get_vdi_client()
    clusters = await client.get_system_stats()
    
    report = f"{get_i18n_text('report_title')}\n\n"
    report += f"{get_i18n_text('report_clusters')}\n"

    if isinstance(clusters, dict):
        clusters = clusters.get("records") or clusters.get("data") or clusters.get("list") or []

    if not clusters:
        return report + "- 无"

    for cluster in clusters:
        if not isinstance(cluster, dict):
            report += f"- {cluster}\n"
            continue
        name = cluster.get("name") or cluster.get("clusterName") or cluster.get("id") or cluster.get("iaasId") or "-"
        status = cluster.get("status") or cluster.get("state") or cluster.get("health") or "-"
        report += f"- {name}: {status}\n"
    
    return report.rstrip()


def _find_desktop_id(desktops, desktop_name: str) -> str:
    desktop = _find_desktop(desktops, desktop_name)
    desktop_id = _get_desktop_id(desktop)
    if not desktop_id:
        raise ValueError(f"Desktop matched but has no id: {desktop_name}")
    return desktop_id


def _find_desktop(desktops, desktop_name: str) -> dict:
    target = _normalize_desktop_match_text(desktop_name)
    partial_matches = []
    available_names = []

    for desktop in _extract_desktop_items(desktops):
        if not isinstance(desktop, dict):
            continue

        desktop_id = _get_desktop_id(desktop)
        candidate_names = _get_desktop_names(desktop)
        if candidate_names:
            available_names.append(candidate_names[0])
        if not desktop_id:
            continue

        normalized_names = [_normalize_desktop_match_text(name) for name in candidate_names]
        if target in normalized_names:
            return desktop

        if any(target and (name.startswith(target) or target in name) for name in normalized_names):
            partial_matches.append((desktop, candidate_names[0] if candidate_names else desktop_id))

    if len(partial_matches) == 1:
        return partial_matches[0][0]
    if len(partial_matches) > 1:
        matches = ", ".join(name for _, name in partial_matches[:10])
        raise ValueError(f"Multiple desktops match: {desktop_name}. Candidates: {matches}")

    available = ", ".join(available_names[:10]) or "-"
    raise ValueError(f"Desktop not found: {desktop_name}. Available desktops: {available}")


def _extract_desktop_items(payload):
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []

    for key in ("records", "results", "list", "items"):
        value = payload.get(key)
        if isinstance(value, list):
            return value

    data = payload.get("data")
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return _extract_desktop_items(data)

    return []


def _get_desktop_names(desktop: dict) -> list[str]:
    names = []
    for key in ("name", "desktopName", "resourceName", "label", "value"):
        value = desktop.get(key)
        if value:
            names.append(str(value))
    return names


def _get_desktop_id(desktop: dict) -> Optional[str]:
    for key in ("id", "desktopId", "resourceId", "uuid", "ref", "key"):
        value = desktop.get(key)
        if value:
            return str(value)
    return None


def _normalize_desktop_match_text(value: str) -> str:
    return str(value or "").strip().lower()
