import asyncio

from app.engine import run_pipeline, topo_levels
from app.fabric_client import MockFabricClient
from app.models import Pipeline, RunState

PIPE = {
    "name": "demo",
    "nodes": [
        {"id": "ws", "type": "create_workspace", "params": {"displayName": "Sales Dev"}},
        {"id": "cap", "type": "assign_capacity", "params": {"capacityId": "cap-123"}},
        {"id": "perm", "type": "assign_permissions",
         "params": {"principalId": "user-1", "principalType": "User", "role": "Admin"}},
        {"id": "perm2", "type": "assign_permissions",
         "params": {"workspaceId": "{{ws.workspaceId}}", "principalId": "grp-1",
                    "principalType": "Group", "role": "Viewer"}},
    ],
    "edges": [
        {"source": "ws", "target": "cap"},
        {"source": "cap", "target": "perm"},
        {"source": "ws", "target": "perm2"},
    ],
}


def run(pipe, client=None, dry=False):
    client = client or MockFabricClient(delay=0)
    state = RunState(id="t")
    asyncio.run(run_pipeline(Pipeline(**pipe), client, state, dry))
    return state, client


def test_levels():
    assert topo_levels(Pipeline(**PIPE)) == [["ws"], ["cap", "perm2"], ["perm"]]


def test_run_passes_outputs_downstream():
    state, client = run(PIPE)
    assert state.status == "succeeded", state
    ws_id = state.nodes["ws"].outputs["workspaceId"]
    assert client.workspaces[ws_id]["capacityId"] == "cap-123"
    roles = {r["principal"]["id"]: r["role"] for r in client.roles[ws_id]}
    assert roles == {"user-1": "Admin", "grp-1": "Viewer"}


def test_rerun_is_idempotent():
    client = MockFabricClient(delay=0)
    run(PIPE, client)
    state, _ = run(PIPE, client)
    assert state.status == "succeeded"
    assert len(client.workspaces) == 1
    assert "already exists" in state.nodes["ws"].logs[0]


def test_failure_skips_downstream():
    pipe = {**PIPE, "nodes": [dict(n) for n in PIPE["nodes"]]}
    pipe["nodes"][1] = {"id": "cap", "type": "assign_capacity", "params": {}}
    state, _ = run(pipe)
    assert state.status == "failed"
    assert state.nodes["cap"].status == "failed"
    assert state.nodes["perm"].status == "skipped"
    assert state.nodes["perm2"].status == "succeeded"


def test_cycle_rejected():
    pipe = {**PIPE, "edges": PIPE["edges"] + [{"source": "perm", "target": "ws"}]}
    state, _ = run(pipe)
    assert state.status == "failed"
    assert "cycle" in state.nodes["ws"].error


def test_dry_run_makes_no_calls():
    state, client = run(PIPE, dry=True)
    assert state.status == "succeeded"
    assert client.workspaces == {}
    assert "<ws.workspaceId>" in state.nodes["perm"].logs[0]
