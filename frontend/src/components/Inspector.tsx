import type { Edge } from '@xyflow/react'
import { useTasks } from '../tasksContext'
import type { RunState, TaskNode } from '../types'

type Props = {
  node: TaskNode | undefined
  nodes: TaskNode[]
  edges: Edge[]
  run: RunState | null
  onChange: (id: string, params: Record<string, string>) => void
  onDelete: (id: string) => void
}

export function Inspector({ node, nodes, edges, run, onChange, onDelete }: Props) {
  const tasks = useTasks()
  if (!node) return <RunSummary run={run} nodes={nodes} />
  const task = tasks[node.data.taskType]
  if (!task) return <aside className="inspector">Unknown task {node.data.taskType}</aside>

  const upstream = edges.filter((e) => e.target === node.id).map((e) => e.source)
  const set = (name: string, value: string) => onChange(node.id, { ...node.data.params, [name]: value })
  const r = node.data.run

  return (
    <aside className="inspector">
      <h3>{task.label}</h3>
      <p className="hint">{task.description}</p>
      <div className="field">
        <label>Node ID</label>
        <code>{node.id}</code>
      </div>
      {task.params.map((p) => {
        const value = node.data.params[p.name] ?? p.default ?? ''
        return (
          <div className="field" key={p.name}>
            <label>
              {p.label}
              {p.required && !p.inherit && <span className="req">*</span>}
            </label>
            {p.kind === 'select' ? (
              <select value={value} onChange={(e) => set(p.name, e.target.value)}>
                {p.options?.map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </select>
            ) : p.kind === 'text' ? (
              <textarea value={value} onChange={(e) => set(p.name, e.target.value)} rows={3} />
            ) : (
              <input
                value={value}
                placeholder={p.inherit && upstream.length ? `from upstream (${upstream.join(', ')})` : ''}
                onChange={(e) => set(p.name, e.target.value)}
              />
            )}
            {p.help && <small>{p.help}</small>}
          </div>
        )
      })}
      <p className="hint">
        Outputs: {task.outputs.map((o) => <code key={o}>{`{{${node.id}.${o}}}`}</code>)}
      </p>
      {r && (
        <div className="node-run">
          <h4>Last run: {r.status}</h4>
          {r.error && <div className="error">{r.error}</div>}
          <pre>{r.logs.join('\n') || 'No logs'}</pre>
          {Object.keys(r.outputs).length > 0 && <pre>{JSON.stringify(r.outputs, null, 2)}</pre>}
        </div>
      )}
      <button className="danger" onClick={() => onDelete(node.id)}>
        Delete node
      </button>
    </aside>
  )
}

function RunSummary({ run, nodes }: { run: RunState | null; nodes: TaskNode[] }) {
  return (
    <aside className="inspector">
      <h3>Run log</h3>
      {!run && <p className="hint">Select a node to edit it, or press Run to deploy the pipeline.</p>}
      {run && (
        <>
          <p>
            {run.dry_run ? 'Dry run' : 'Run'} <strong>{run.status}</strong>
          </p>
          {nodes.map((n) => {
            const r = run.nodes[n.id]
            if (!r) return null
            return (
              <div key={n.id} className="node-run">
                <h4>
                  {n.id} <span className={`badge badge-${r.status}`}>{r.status}</span>
                </h4>
                {r.logs.length > 0 && <pre>{r.logs.join('\n')}</pre>}
              </div>
            )
          })}
        </>
      )}
    </aside>
  )
}
