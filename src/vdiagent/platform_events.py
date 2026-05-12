import asyncio
import json
import logging
import os
from typing import Any, Awaitable, Callable, Dict, Mapping, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


logger = logging.getLogger("vdiagent.platform_events")


NormalizedEvent = Dict[str, Any]
EventHandler = Callable[[NormalizedEvent], Awaitable[None]]
ClientFactory = Callable[[bool], Any]
DEFAULT_NAMESPACE = "/"
FRONT_ROOM = "FRONT_ROOM"


def normalize_platform_event(raw: Any) -> NormalizedEvent:
    if isinstance(raw, (bytes, str)):
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError):
            return {"event_type": "message", "message": raw.decode() if isinstance(raw, bytes) else raw}

    if not isinstance(raw, Mapping):
        return {"event_type": "unknown", "payload": raw}

    normalized = dict(raw)
    event_type = normalized.pop("type", None) or normalized.get("event_type")

    if not event_type:
        if "task_id" in normalized or "status" in normalized:
            event_type = "task.status"
        elif any(key in normalized for key in ("message", "alert", "severity", "title")):
            event_type = "alert"
        else:
            event_type = "unknown"

    if "alert" in normalized and "message" not in normalized:
        normalized["message"] = normalized["alert"]

    normalized["event_type"] = event_type
    return normalized


def build_socketio_connect_config(url: str, auth_token: Optional[str]) -> Dict[str, Any]:
    parsed = urlparse(url)
    filtered_query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if key.lower() not in {"eio", "transport"}
    ]
    connect_url = urlunparse(
        (parsed.scheme, parsed.netloc, "", "", urlencode(filtered_query), "")
    )
    socketio_path = parsed.path.strip("/") or "socket.io"
    headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

    return {
        "connect_url": connect_url,
        "socketio_path": socketio_path,
        "headers": headers,
        "namespaces": [DEFAULT_NAMESPACE],
        "transports": ["websocket"],
        "ssl_verify": _parse_tls_verify(),
    }


def create_socketio_client(ssl_verify: bool):
    try:
        import socketio
    except ImportError as exc:
        raise RuntimeError(
            "python-socketio[asyncio_client] is required for platform event listening"
        ) from exc

    return socketio.AsyncClient(
        reconnection=True,
        logger=False,
        engineio_logger=False,
        ssl_verify=ssl_verify,
    )


def _parse_tls_verify() -> bool:
    value = os.getenv("VDI_TLS_VERIFY")
    if value is None:
        return True
    return value.strip().lower() not in {"0", "false", "no", "off"}


class PlatformEventListener:
    def __init__(
        self,
        url: str,
        auth_token: Optional[str] = None,
        event_handler: Optional[EventHandler] = None,
        client_factory: Optional[ClientFactory] = None,
    ):
        self.url = url
        self.auth_token = auth_token
        self._event_handler = event_handler or self._log_event
        self._client_factory = client_factory or create_socketio_client
        self._client = None
        self._namespace_handler = None

    async def start(self):
        if self._client is not None:
            return

        connect_config = build_socketio_connect_config(self.url, self.auth_token)
        client = self._client_factory(connect_config["ssl_verify"])
        namespace_handler = create_platform_namespace(self, DEFAULT_NAMESPACE)
        client.register_namespace(namespace_handler)
        await client.connect(
            connect_config["connect_url"],
            headers=connect_config["headers"],
            namespaces=connect_config["namespaces"],
            socketio_path=connect_config["socketio_path"],
            transports=connect_config["transports"],
        )
        await client.emit("join", FRONT_ROOM, namespace=DEFAULT_NAMESPACE)
        self._client = client
        self._namespace_handler = namespace_handler

    async def stop(self):
        if self._client is None:
            return

        try:
            await self._client.disconnect()
        finally:
            self._client = None
            self._namespace_handler = None

    @staticmethod
    async def _log_event(event: NormalizedEvent):
        logger.info("Received platform event: %s", event)


class _PlatformNamespace:
    pass


def create_platform_namespace(listener: PlatformEventListener, namespace: str):
    try:
        import socketio
    except ImportError as exc:
        raise RuntimeError(
            "python-socketio[asyncio_client] is required for platform event listening"
        ) from exc

    class _Namespace(socketio.AsyncClientNamespace):
        async def on_connect(inner_self):
            logger.info("Connected to platform namespace %s", namespace)

        async def on_disconnect(inner_self):
            logger.warning("Platform namespace %s disconnected", namespace)

        async def trigger_event(inner_self, event, *args):
            if event in {"connect", "disconnect"}:
                return await super().trigger_event(event, *args)

            payload = _coerce_socketio_payload(event, *args)
            try:
                await listener._event_handler(normalize_platform_event(payload))
            except Exception as exc:
                logger.warning("Failed to handle platform event: %s", exc)

    return _Namespace(namespace)


def _coerce_socketio_payload(event_name: str, *args: Any) -> Any:
    if len(args) == 1:
        payload = args[0]
    else:
        payload = {"args": list(args)}

    if event_name == "message":
        return payload

    if isinstance(payload, Mapping):
        normalized = dict(payload)
        normalized.setdefault("event_name", event_name)
        return normalized

    return {"event_name": event_name, "payload": payload}
