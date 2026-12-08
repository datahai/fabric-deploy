# Fabric Deploy

A drag-and-drop canvas for deploying Microsoft Fabric infrastructure. Drop tasks such as
**Create Workspace**, **Assign Capacity** and **Assign Permissions** onto the canvas, wire them
together, and press **Run**. Tasks run in dependency order through the
[Fabric REST API](https://learn.microsoft.com/en-us/rest/api/fabric/core/workspaces), and each
task's outputs (such as the new workspace ID) flow to the tasks downstream of it.

![Screenshot](docs/screenshot.png)

## Features

- **Canvas** built with React Flow: drag tasks from the palette, connect them, edit parameters in the side panel.
- **Dependency engine**: the graph is sorted topologically; independent branches run in parallel, and a failure skips only the tasks downstream of it. Cycles are rejected.
- **Outputs flow downstream**: leave *Workspace ID* blank to use the workspace from the upstream task, or reference any output explicitly with `{{nodeId.outputName}}`.
- **Re-runnable**: Create Workspace reuses a workspace with the same name, and Assign Permissions skips role assignments that already exist.
- **Dry run** shows what would happen without calling Fabric.
- **Live status** per node, with logs and outputs.
- **Pipelines as JSON**: Save and Open pipelines so they can live in Git (see [`examples/`](examples/)). The canvas also autosaves to your browser.
- **Mock mode** (`FABRIC_MOCK=1`) runs against an in-memory fake Fabric, so you can try it without a tenant.
- Handles Fabric long-running operations (202 + `Location` polling) and throttling (429 + `Retry-After`).

## Quick start

Requirements: Python 3.11+ and Node 20+.

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
FABRIC_MOCK=1 uvicorn app.main:app --reload --port 8000   # Windows PowerShell: $env:FABRIC_MOCK=1; uvicorn ...

# Frontend (second terminal)
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The sample pipeline loads on first visit.

To serve everything from one port instead, run `npm run build` in `frontend/` and open http://localhost:8000.

## Connecting to real Fabric

Drop `FABRIC_MOCK` and choose one of:

1. **Your own login**: run `az login`. The backend uses `DefaultAzureCredential`, which picks up the Azure CLI session.
2. **Service principal**: set `FABRIC_TENANT_ID`, `FABRIC_CLIENT_ID` and `FABRIC_CLIENT_SECRET` (see `.env.example`).

For a service principal:

- A Fabric admin must enable *Service principals can use Fabric APIs* in the tenant settings (ideally scoped to a security group containing the principal).
- To assign capacities, the principal needs to be a capacity admin or contributor on that capacity.
- To add role assignments, it needs the Admin role on the workspace (it gets that automatically on workspaces it creates).

The token scope is `https://api.fabric.microsoft.com/.default`.

## Task reference

| Task | Fabric API | Parameters | Outputs |
|---|---|---|---|
| Create Workspace | `POST /v1/workspaces` | `displayName`, `description` | `workspaceId`, `workspaceName` |
| Assign Capacity | `POST /v1/workspaces/{id}/assignToCapacity` | `workspaceId`, `capacityId` | `workspaceId`, `capacityId` |
| Assign Permissions | `POST /v1/workspaces/{id}/roleAssignments` | `workspaceId`, `principalId`, `principalType`, `role` | `workspaceId` |

## Adding a task type

Add an entry to `TASKS` in [`backend/app/tasks.py`](backend/app/tasks.py) with its parameters, outputs and an async
`run` function, and a matching method on the Fabric client. The UI reads task definitions from
`GET /api/tasks`, so the palette and parameter form update automatically.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/tasks` | Task types and their parameter schemas |
| POST | `/api/validate` | Check a pipeline for unknown tasks and cycles |
| POST | `/api/runs` | Start a run: `{ "pipeline": {...}, "dry_run": false }` |
| GET | `/api/runs/{id}` | Run status, per-node logs and outputs |

## Tests

```bash
cd backend && pytest
```

## Roadmap ideas

- More tasks: lakehouse, warehouse, notebook, Git connection, domain assignment, workspace identity
- Entra sign-in in the browser instead of a backend credential
- Run history persisted to disk
- Environment variables per pipeline (dev, test, prod)
