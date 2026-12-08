import type { Edge, Node } from '@xyflow/react'

export type ParamDef = {
  name: string
  label: string
  kind: 'string' | 'text' | 'select'
  required: boolean
  options?: string[] | null
  default?: string | null
  inherit: boolean
  help: string
}

export type TaskDef = {
  type: string
  label: string
  description: string
  color: string
  outputs: string[]
  params: ParamDef[]
}

export type NodeStatus = 'pending' | 'running' | 'succeeded' | 'failed' | 'skipped'

export type NodeRun = {
  status: NodeStatus
  outputs: Record<string, unknown>
  logs: string[]
  error: string | null
}

export type RunState = {
  id: string
  status: 'running' | 'succeeded' | 'failed'
  dry_run: boolean
  nodes: Record<string, NodeRun>
}

export type TaskNodeData = {
  taskType: string
  params: Record<string, string>
  run?: NodeRun
}

export type TaskNode = Node<TaskNodeData, 'task'>

export type PipelineFile = {
  name: string
  nodes: { id: string; type: string; params: Record<string, string>; position?: { x: number; y: number } }[]
  edges: { id?: string; source: string; target: string }[]
}

export function toPipeline(name: string, nodes: TaskNode[], edges: Edge[]): PipelineFile {
  return {
    name,
    nodes: nodes.map((n) => ({
      id: n.id,
      type: n.data.taskType,
      params: n.data.params,
      position: { x: Math.round(n.position.x), y: Math.round(n.position.y) },
    })),
    edges: edges.map((e) => ({ id: e.id, source: e.source, target: e.target })),
  }
}

export function fromPipeline(p: PipelineFile): { nodes: TaskNode[]; edges: Edge[] } {
  return {
    nodes: p.nodes.map((n, i) => ({
      id: n.id,
      type: 'task',
      position: n.position ?? { x: 80 + i * 260, y: 120 },
      data: { taskType: n.type, params: n.params ?? {} },
    })),
    edges: p.edges.map((e) => ({ id: e.id ?? `${e.source}-${e.target}`, source: e.source, target: e.target })),
  }
}
