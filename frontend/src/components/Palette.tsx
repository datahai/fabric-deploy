import type { TaskDef } from '../types'

type Props = { tasks: TaskDef[]; loadError: string | null; onRetry: () => void }

export function Palette({ tasks, loadError, onRetry }: Props) {
  return (
    <aside className="palette">
      <h3>Tasks</h3>
      {loadError ? (
        <div className="palette-error">
          <strong>Can't load tasks from the backend.</strong>
          <p>{loadError}</p>
          <p>
            Check the backend is running on port 8000: open{' '}
            <a href="http://127.0.0.1:8000/api/tasks" target="_blank" rel="noreferrer">
              127.0.0.1:8000/api/tasks
            </a>{' '}
            and you should see JSON.
          </p>
          <button onClick={onRetry}>Retry</button>
        </div>
      ) : tasks.length === 0 ? (
        <p className="hint">Loading tasks…</p>
      ) : (
        <p className="hint">Drag onto the canvas, then connect them left to right.</p>
      )}
      {tasks.map((t) => (
        <div
          key={t.type}
          className="palette-item"
          style={{ borderLeftColor: t.color }}
          draggable
          onDragStart={(e) => {
            e.dataTransfer.setData('application/fabric-task', t.type)
            e.dataTransfer.effectAllowed = 'move'
          }}
          title={t.description}
        >
          <strong>{t.label}</strong>
          <span>{t.description}</span>
        </div>
      ))}
    </aside>
  )
}
