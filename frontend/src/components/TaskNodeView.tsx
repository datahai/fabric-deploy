import { Handle, Position, type NodeProps } from '@xyflow/react'
import { useTasks } from '../tasksContext'
import type { TaskNode } from '../types'

const STATUS_ICON: Record<string, string> = {
  pending: '○',
  running: '◐',
  succeeded: '✓',
  failed: '✕',
  skipped: '–',
}

export function TaskNodeView({ id, data, selected }: NodeProps<TaskNode>) {
  const task = useTasks()[data.taskType]
  const status = data.run?.status
  const summaryParam = task?.params.find((p) => !p.inherit && data.params[p.name])
  return (
    <div
      className={`task-node ${selected ? 'selected' : ''} ${status ? `status-${status}` : ''}`}
      style={{ borderTopColor: task?.color ?? '#888' }}
    >
      <Handle type="target" position={Position.Left} />
      <div className="task-node-header">
        <span className="task-node-title">{task?.label ?? data.taskType}</span>
        {status && <span className={`badge badge-${status}`}>{STATUS_ICON[status]} {status}</span>}
      </div>
      <div className="task-node-sub">
        {summaryParam ? data.params[summaryParam.name] : <em>Not configured</em>}
      </div>
      <div className="task-node-id">{id}</div>
      <Handle type="source" position={Position.Right} />
    </div>
  )
}
