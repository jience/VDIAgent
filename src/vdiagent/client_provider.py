import os

from vdiagent.client import VDIClient

_vdi_client = None


def _parse_tls_verify():
    value = os.getenv("VDI_TLS_VERIFY")
    if value is None:
        return True
    return value.strip().lower() not in {"0", "false", "no", "off"}


def _client_is_closed(client):
    return bool(
        getattr(client, "_closed", False)
        or getattr(client, "closed", False)
        or getattr(client, "is_closed", False)
    )


def _build_vdi_client(base_url, token, tls_verify):
    try:
        return VDIClient(base_url=base_url, token=token, verify=tls_verify)
    except TypeError as exc:
        if "verify" not in str(exc):
            raise
        return VDIClient(base_url=base_url, token=token)


def reset_vdi_client():
    global _vdi_client
    _vdi_client = None


def get_vdi_client():
    global _vdi_client

    if _vdi_client is not None and not _client_is_closed(_vdi_client):
        return _vdi_client

    base_url = os.getenv("VDI_BASE_URL")
    token = os.getenv("VDI_AUTH_TOKEN")
    if not base_url:
        raise RuntimeError("VDI_BASE_URL must be set")
    if not token:
        raise RuntimeError("VDI_AUTH_TOKEN must be set")

    _vdi_client = _build_vdi_client(base_url, token, _parse_tls_verify())
    return _vdi_client
