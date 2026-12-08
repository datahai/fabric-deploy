from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Node(BaseModel):
    id: str
    type: str
    params: dict[str, Any] = Field(default_factory=dict)
    position: dict[str, float] | None = None  # canvas layout, ignored by the engine


class Edge(BaseModel):
    id: str | None = None
    source: str
    target: str


class Pipeline(BaseModel):
    name: str = "Untitled pipeline"
    nodes: list[Node]
    edges: list[Edge] = Field(default_factory=list)


NodeStatus = Literal["pending", "running", "succeeded", "failed", "skipped"]


class NodeRun(BaseModel):
    status: NodeStatus = "pending"
    outputs: dict[str, Any] = Field(default_factory=dict)
    logs: list[str] = Field(default_factory=list)
    error: str | None = None


class RunRequest(BaseModel):
    pipeline: Pipeline
    dry_run: bool = False


class RunState(BaseModel):
    id: str
    status: Literal["running", "succeeded", "failed"] = "running"
    dry_run: bool = False
    nodes: dict[str, NodeRun] = Field(default_factory=dict)
