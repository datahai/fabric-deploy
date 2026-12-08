from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .engine import ValidationError, run_pipeline, validate
from .fabric_client import MockFabricClient, make_client
from .models import Pipeline, RunRequest, RunState
from .tasks import describe_tasks

app = FastAPI(title="Fabric Deploy")
app.add_middleware(
    CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"]
)

RUNS: dict[str, RunState] = {}
_tasks: set[asyncio.Task] = set()
_client = None


def client():
    global _client
    if _client is None:
        _client = make_client()
    return _client


@app.get("/api/health")
def health():
    return {"ok": True, "mock": isinstance(client(), MockFabricClient)}


@app.get("/api/tasks")
def tasks():
    return describe_tasks()


@app.post("/api/validate")
def validate_pipeline(pipeline: Pipeline):
    try:
        validate(pipeline)
    except ValidationError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.post("/api/runs")
async def start_run(req: RunRequest) -> RunState:
    state = RunState(id=str(uuid.uuid4()), dry_run=req.dry_run)
    RUNS[state.id] = state
    t = asyncio.create_task(run_pipeline(req.pipeline, client(), state, req.dry_run))
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    await asyncio.sleep(0)
    return state


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> RunState:
    if run_id not in RUNS:
        raise HTTPException(404, "Run not found")
    return RUNS[run_id]


# Serve the built frontend if present (npm run build in ../frontend)
_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _dist.exists() and not os.getenv("FABRIC_NO_STATIC"):
    app.mount("/", StaticFiles(directory=_dist, html=True), name="ui")
