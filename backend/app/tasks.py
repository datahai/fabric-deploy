"""Task types available on the canvas.

Each task declares its parameters (used by the UI to render a form) and its outputs
(passed to downstream tasks). Adding a new node type means adding one entry here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from .fabric_client import FabricClient, FabricError

Log = Callable[[str], None]


@dataclass
class Param:
    name: str
    label: str
    kind: str = "string"  # string | text | select
    required: bool = True
    options: list[str] | None = None
    default: Any = None
    inherit: bool = False  # filled from an upstream output of the same name when left blank
    help: str = ""


@dataclass
class TaskType:
    type: str
    label: str
    description: str
    params: list[Param]
    outputs: list[str]
    run: Callable[[FabricClient, dict, Log], Awaitable[dict]]
    plan: Callable[[dict], str]
    color: str = "#0f6cbd"
    tags: list[str] = field(default_factory=list)


# ---- Create Workspace -------------------------------------------------------

async def _create_workspace(client: FabricClient, p: dict, log: Log) -> dict:
    name = p["displayName"]
    existing = await client.find_workspace(name)
    if existing:
        log(f"Workspace '{name}' already exists ({existing['id']}), reusing it")
        return {"workspaceId": existing["id"], "workspaceName": name}
    ws = await client.create_workspace(name, p.get("description"))
    log(f"Created workspace '{name}' ({ws['id']})")
    return {"workspaceId": ws["id"], "workspaceName": name}


# ---- Assign Capacity --------------------------------------------------------

async def _assign_capacity(client: FabricClient, p: dict, log: Log) -> dict:
    await client.assign_to_capacity(p["workspaceId"], p["capacityId"])
    log(f"Assigned workspace {p['workspaceId']} to capacity {p['capacityId']}")
    return {"workspaceId": p["workspaceId"], "capacityId": p["capacityId"]}


# ---- Assign Permissions -----------------------------------------------------

async def _assign_permissions(client: FabricClient, p: dict, log: Log) -> dict:
    ws, pid, role = p["workspaceId"], p["principalId"], p["role"]
    for ra in await client.list_role_assignments(ws):
        if ra.get("principal", {}).get("id") == pid:
            if ra.get("role") == role:
                log(f"{p['principalType']} {pid} already has {role}, nothing to do")
                return {"workspaceId": ws}
            raise FabricError(
                f"{pid} already has role {ra.get('role')}; change it in Fabric or remove it first"
            )
    await client.add_role_assignment(ws, pid, p["principalType"], role)
    log(f"Granted {role} to {p['principalType']} {pid}")
    return {"workspaceId": ws}


WORKSPACE_ID = Param(
    "workspaceId", "Workspace ID", inherit=True,
    help="Leave blank to use the workspace from the upstream task",
)

TASKS: dict[str, TaskType] = {
    t.type: t
    for t in [
        TaskType(
            type="create_workspace",
            label="Create Workspace",
            description="Creates a Fabric workspace, or reuses one with the same name.",
            params=[
                Param("displayName", "Workspace name"),
                Param("description", "Description", kind="text", required=False),
            ],
            outputs=["workspaceId", "workspaceName"],
            run=_create_workspace,
            plan=lambda p: f"Create workspace '{p['displayName']}' if it does not exist",
            color="#0f6cbd",
        ),
        TaskType(
            type="assign_capacity",
            label="Assign Capacity",
            description="Assigns the workspace to a Fabric capacity.",
            params=[WORKSPACE_ID, Param("capacityId", "Capacity ID", help="GUID of the capacity")],
            outputs=["workspaceId", "capacityId"],
            run=_assign_capacity,
            plan=lambda p: f"Assign workspace {p['workspaceId']} to capacity {p['capacityId']}",
            color="#8764b8",
        ),
        TaskType(
            type="assign_permissions",
            label="Assign Permissions",
            description="Adds a workspace role assignment for a user, group or service principal.",
            params=[
                WORKSPACE_ID,
                Param("principalId", "Principal object ID", help="Entra object ID"),
                Param(
                    "principalType", "Principal type", kind="select",
                    options=["User", "Group", "ServicePrincipal", "ServicePrincipalProfile"],
                    default="User",
                ),
                Param(
                    "role", "Role", kind="select",
                    options=["Admin", "Member", "Contributor", "Viewer"], default="Viewer",
                ),
            ],
            outputs=["workspaceId"],
            run=_assign_permissions,
            plan=lambda p: f"Grant {p['role']} on {p['workspaceId']} to {p['principalType']} {p['principalId']}",
            color="#107c10",
        ),
    ]
}


def describe_tasks() -> list[dict]:
    return [
        {
            "type": t.type,
            "label": t.label,
            "description": t.description,
            "color": t.color,
            "outputs": t.outputs,
            "params": [p.__dict__ for p in t.params],
        }
        for t in TASKS.values()
    ]
