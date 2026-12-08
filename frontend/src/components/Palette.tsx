import type { TaskDef } from '../types'

export function Palette({ tasks }: { tasks: TaskDef[] }) {
  return (
    <aside className="palette">
      <h3>Tasks</h3>
      <p className="hint">Drag onto the canvas, then connect them left to right.</p>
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
