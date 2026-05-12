from typing import Any, Dict, Optional, Union

import httpx


class VDIClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        timeout: Union[float, httpx.Timeout] = 10.0,
        verify: bool = True,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self._closed = False
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"X-Auth-Token": token},
            transport=transport,
            timeout=timeout,
            verify=verify,
            trust_env=False,
        )

    async def __aenter__(self) -> "VDIClient":
        self._ensure_open()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._closed:
            return
        try:
            await self._client.aclose()
        finally:
            self._closed = True

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("VDIClient is closed")

    async def _post(self, path: str, payload: Optional[Dict[str, Any]] = None) -> Any:
        self._ensure_open()
        try:
            response = await self._client.post(
                f"/api/vdi-server/{path.lstrip('/')}",
                json=payload or {},
            )
        except httpx.HTTPError as exc:
            raise RuntimeError(str(exc)) from exc
        if response.is_error:
            raise RuntimeError(self._extract_error_message(response))
        if not response.content:
            return None
        return response.json()

    @staticmethod
    def _extract_error_message(response: httpx.Response) -> str:
        try:
            body = response.json()
        except ValueError:
            body = None

        if isinstance(body, dict):
            for key in ("message", "error", "detail"):
                message = body.get(key)
                if message:
                    return str(message)

        text = response.text.strip()
        if text:
            return text
        return "HTTP {0}".format(response.status_code)

    async def list_desktops(self) -> Any:
        return await self._post("desktop/listDesktop")

    async def create_desktops(self, payload: Dict[str, Any]) -> Any:
        return await self._post("desktop/createDesktop", payload)

    async def bind_user_to_desktop(self, user_id: str, desktop_id: str) -> Any:
        return await self._post(
            "desktop/bindUserToDesktop",
            {"userId": user_id, "desktopId": desktop_id},
        )

    async def list_users(self) -> Any:
        return await self._post("user/listUser")

    async def get_vm_status(self, desktop_id: str) -> Any:
        return await self._post("desktop/getDesktop", {"id": desktop_id})

    async def restart_vm(self, desktop_id: str) -> Any:
        return await self._post("desktop/rebootDesktop", {"desktopId": desktop_id})

    async def get_system_stats(self) -> Any:
        return await self._post("iaas/listIaas")

    async def handle_workflow(
        self,
        workflow_ids: list[str],
        status: str,
        description: str,
    ) -> Any:
        return await self._post(
            "workflow/handleWorkflow",
            {
                "workflowIds": workflow_ids,
                "status": status,
                "description": description,
            },
        )
