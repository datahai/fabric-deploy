"""Thin client for the Microsoft Fabric REST API.

Docs: https://learn.microsoft.com/en-us/rest/api/fabric/core/workspaces
"""
from __future__ import annotations

import asyncio
import os
import uuid
from typing import Any, Protocol

import httpx

FABRIC_API = "https://api.fabric.microsoft.com/v1"
FABRIC_SCOPE = "https://api.fabric.microsoft.com/.default"


class FabricError(Exception):
    pass


class FabricClient(Protocol):
    async def find_workspace(self, display_name: str) -> dict | None: ...
    async def create_workspace(self, display_name: str, description: str | None) -> dict: ...
    async def assign_to_capacity(self, workspace_id: str, capacity_id: str) -> None: ...
    async def list_role_assignments(self, workspace_id: str) -> list[dict]: ...
    async def add_role_assignment(
        self, workspace_id: str, principal_id: str, principal_type: str, role: str
    ) -> dict: ...


def _credential():
    """Service principal if FABRIC_CLIENT_SECRET is set, otherwise the default chain
    (Azure CLI login, managed identity, VS Code, ...)."""
    from azure.identity import ClientSecretCredential, DefaultAzureCredential

    tenant = os.getenv("FABRIC_TENANT_ID")
    client = os.getenv("FABRIC_CLIENT_ID")
    secret = os.getenv("FABRIC_CLIENT_SECRET")
    if tenant and client and secret:
        return ClientSecretCredential(tenant, client, secret)
    return DefaultAzureCredential()


class HttpFabricClient:
    def __init__(self, base_url: str = FABRIC_API, credential=None, poll_interval: float = 2.0):
        self.base_url = base_url
        self.credential = credential or _credential()
        self.poll_interval = poll_interval

    def _headers(self) -> dict[str, str]:
        token = self.credential.get_token(FABRIC_SCOPE).token
        return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    async def _request(self, method: str, path: str, json: Any = None) -> httpx.Response:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=60) as http:
            for attempt in range(5):
                resp = await http.request(method, url, json=json, headers=self._headers())
                if resp.status_code == 429:  # throttled: honour Retry-After
                    await asyncio.sleep(float(resp.headers.get("Retry-After", 5)))
                    continue
                break
            if resp.status_code == 202 and "Location" in resp.headers:
                return await self._poll(http, resp)
            if resp.status_code >= 400:
                raise FabricError(f"{method} {path} -> {resp.status_code}: {resp.text}")
            return resp

    async def _poll(self, http: httpx.AsyncClient, resp: httpx.Response) -> httpx.Response:
        """Long-running operation: poll the Location header until it completes."""
        location = resp.headers["Location"]
        while True:
            await asyncio.sleep(float(resp.headers.get("Retry-After", self.poll_interval)))
            resp = await http.get(location, headers=self._headers())
            if resp.status_code >= 400:
                raise FabricError(f"Polling {location} -> {resp.status_code}: {resp.text}")
            if resp.status_code == 200:
                body = resp.json() if resp.content else {}
                status = body.get("status")
                if status in (None, "Succeeded"):
                    return resp
                if status == "Failed":
                    raise FabricError(f"Operation failed: {body.get('error')}")

    async def _paged(self, path: str) -> list[dict]:
        items, url = [], path
        while url:
            body = (await self._request("GET", url)).json()
            items.extend(body.get("value", []))
            url = body.get("continuationUri")
        return items

    async def find_workspace(self, display_name: str) -> dict | None:
        for ws in await self._paged("/workspaces"):
            if ws.get("displayName") == display_name:
                return ws
        return None

    async def create_workspace(self, display_name: str, description: str | None) -> dict:
        body = {"displayName": display_name}
        if description:
            body["description"] = description
        return (await self._request("POST", "/workspaces", body)).json()

    async def assign_to_capacity(self, workspace_id: str, capacity_id: str) -> None:
        await self._request(
            "POST", f"/workspaces/{workspace_id}/assignToCapacity", {"capacityId": capacity_id}
        )

    async def list_role_assignments(self, workspace_id: str) -> list[dict]:
        return await self._paged(f"/workspaces/{workspace_id}/roleAssignments")

    async def add_role_assignment(
        self, workspace_id: str, principal_id: str, principal_type: str, role: str
    ) -> dict:
        body = {"principal": {"id": principal_id, "type": principal_type}, "role": role}
        return (await self._request("POST", f"/workspaces/{workspace_id}/roleAssignments", body)).json()


class MockFabricClient:
    """In-memory stand-in so the app can be tried without a Fabric tenant (FABRIC_MOCK=1)."""

    def __init__(self, delay: float = 0.6):
        self.delay = delay
        self.workspaces: dict[str, dict] = {}
        self.roles: dict[str, list[dict]] = {}

    async def find_workspace(self, display_name: str) -> dict | None:
        await asyncio.sleep(self.delay / 3)
        return next((w for w in self.workspaces.values() if w["displayName"] == display_name), None)

    async def create_workspace(self, display_name: str, description: str | None) -> dict:
        await asyncio.sleep(self.delay)
        ws = {"id": str(uuid.uuid4()), "displayName": display_name, "description": description or ""}
        self.workspaces[ws["id"]] = ws
        return ws

    async def assign_to_capacity(self, workspace_id: str, capacity_id: str) -> None:
        await asyncio.sleep(self.delay)
        if workspace_id not in self.workspaces:
            raise FabricError(f"Workspace {workspace_id} not found")
        self.workspaces[workspace_id]["capacityId"] = capacity_id

    async def list_role_assignments(self, workspace_id: str) -> list[dict]:
        await asyncio.sleep(self.delay / 3)
        return self.roles.get(workspace_id, [])

    async def add_role_assignment(
        self, workspace_id: str, principal_id: str, principal_type: str, role: str
    ) -> dict:
        await asyncio.sleep(self.delay)
        if workspace_id not in self.workspaces:
            raise FabricError(f"Workspace {workspace_id} not found")
        ra = {"id": principal_id, "principal": {"id": principal_id, "type": principal_type}, "role": role}
        self.roles.setdefault(workspace_id, []).append(ra)
        return ra


def make_client() -> FabricClient:
    if os.getenv("FABRIC_MOCK", "").lower() in ("1", "true", "yes"):
        return MockFabricClient()
    return HttpFabricClient()
