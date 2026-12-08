import {
  addEdge,
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Connection,
  type Edge,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from './api'
import { Inspector } from './components/Inspector'
import { Palette } from './components/Palette'
import { TaskNodeView } from './components/TaskNodeView'
import sample from './sample.json'
import { TasksContext } from './tasksContext'
import { fromPipeline, toPipeline, type PipelineFile, type RunState, type TaskDef, type TaskNode } from './types'

const nodeTypes = { task: TaskNodeView }
const STORAGE_KEY = 'fabric-deploy:pipeline'
const edgeDefaults = { markerEnd: { type: MarkerType.ArrowClosed }, animated: false }

function initial(): PipelineFile {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved) return JSON.parse(saved)
  } catch {
    /* ignore */
  }
  return sample as unknown as PipelineFile
}

function Editor() {
  const start = useMemo(() => initial(), [])
  const [name, setName] = useState(start.name)
  const [nodes, setNodes, onNodesChange] = useNodesState<TaskNode>(fromPipeline(start).nodes)
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(fromPipeline(start).edges)
  const [tasks, setTasks] = useState<TaskDef[]>([])
  const [mock, setMock] = useState<boolean | null>(null)
  const [run, setRun] = useState<RunState | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const { screenToFlowPosition, fitView } = useReactFlow()

  const taskMap = useMemo(() => Object.fromEntries(tasks.map((t) => [t.type, t])), [tasks])
  const selected = nodes.find((n) => n.selected)
  const running = run?.status === 'running'

  const loadTasks = useCallback(() => {
    api
      .tasks()
      .then(setTasks)
      .catch((e) => setLoadError(e.message))
    api.health().then((h) => setMock(h.mock)).catch(() => {})
  }, [])

  useEffect(loadTasks, [loadTasks])

  // Autosave
  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(toPipeline(name, nodes, edges)))
  }, [name, nodes, edges])

  const onConnect = useCallback(
    (c: Connection) => setEdges((es) => addEdge({ ...c, ...edgeDefaults }, es)),
    [setEdges],
  )

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      const type = e.dataTransfer.getData('application/fabric-task')
      if (!type) return
      const base = type.replace(/_/g, '-')
      let i = 1
      const ids = new Set(nodes.map((n) => n.id))
      while (ids.has(`${base}-${i}`)) i++
      const def = taskMap[type]
      const params = Object.fromEntries(
        (def?.params ?? []).filter((p) => p.default).map((p) => [p.name, String(p.default)]),
      )
      setNodes((ns) => [
        ...ns.map((n) => ({ ...n, selected: false })),
        {
          id: `${base}-${i}`,
          type: 'task',
          position: screenToFlowPosition({ x: e.clientX - 100, y: e.clientY - 30 }),
          data: { taskType: type, params },
          selected: true,
        },
      ])
    },
    [nodes, setNodes, screenToFlowPosition, taskMap],
  )

  const updateParams = (id: string, params: Record<string, string>) =>
    setNodes((ns) => ns.map((n) => (n.id === id ? { ...n, data: { ...n.data, params } } : n)))

  const deleteNode = (id: string) => {
    setNodes((ns) => ns.filter((n) => n.id !== id))
    setEdges((es) => es.filter((e) => e.source !== id && e.target !== id))
  }

  const applyRun = useCallback(
    (state: RunState) => {
      setRun(state)
      setNodes((ns) => ns.map((n) => ({ ...n, data: { ...n.data, run: state.nodes[n.id] } })))
      setEdges((es) =>
        es.map((e) => ({ ...e, ...edgeDefaults, animated: state.nodes[e.target]?.status === 'running' })),
      )
    },
    [setNodes, setEdges],
  )

  const startRun = async (dry: boolean) => {
    setError(null)
    if (!dry && !confirm(`Deploy "${name}" to Fabric${mock ? ' (mock mode)' : ''}?`)) return
    try {
      let state = await api.startRun(toPipeline(name, nodes, edges), dry)
      applyRun(state)
      while (state.status === 'running') {
        await new Promise((r) => setTimeout(r, 400))
        state = await api.getRun(state.id)
        applyRun(state)
      }
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const save = () => {
    const blob = new Blob([JSON.stringify(toPipeline(name, nodes, edges), null, 2)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `${name.replace(/[^\w-]+/g, '-').toLowerCase() || 'pipeline'}.json`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  const load = async (file: File) => {
    try {
      const p = JSON.parse(await file.text()) as PipelineFile
      const g = fromPipeline(p)
      setName(p.name ?? file.name)
      setNodes(g.nodes)
      setEdges(g.edges.map((e) => ({ ...e, ...edgeDefaults })))
      setRun(null)
      setTimeout(() => fitView(), 50)
    } catch (e) {
      setError(`Could not load ${file.name}: ${(e as Error).message}`)
    }
  }

  const clear = () => {
    if (!confirm('Clear the canvas?')) return
    setNodes([])
    setEdges([])
    setRun(null)
  }

  return (
    <TasksContext.Provider value={taskMap}>
      <div className="app">
        <header className="toolbar">
          <span className="brand">Fabric Deploy</span>
          <input className="name" value={name} onChange={(e) => setName(e.target.value)} />
          {mock && <span className="badge badge-skipped">mock mode</span>}
          <div className="spacer" />
          <button onClick={() => fileInput.current?.click()}>Open</button>
          <input
            ref={fileInput}
            type="file"
            accept=".json"
            hidden
            onChange={(e) => e.target.files?.[0] && load(e.target.files[0])}
          />
          <button onClick={save}>Save</button>
          <button onClick={clear}>Clear</button>
          <button disabled={running} onClick={() => startRun(true)}>
            Dry run
          </button>
          <button className="primary" disabled={running || !nodes.length} onClick={() => startRun(false)}>
            {running ? 'Running…' : '▶ Run'}
          </button>
        </header>
        {error && (
          <div className="banner" onClick={() => setError(null)}>
            {error}
          </div>
        )}
        <div className="main">
          <Palette
            tasks={tasks}
            loadError={loadError}
            onRetry={() => {
              setLoadError(null)
              loadTasks()
            }}
          />
          <div className="canvas" onDragOver={(e) => e.preventDefault()} onDrop={onDrop}>
            <ReactFlow
              nodes={nodes}
              edges={edges}
              nodeTypes={nodeTypes}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onConnect={onConnect}
              defaultEdgeOptions={edgeDefaults}
              fitView
              deleteKeyCode={['Backspace', 'Delete']}
            >
              <Background />
              <Controls />
              <MiniMap pannable zoomable />
            </ReactFlow>
          </div>
          <Inspector
            node={selected}
            nodes={nodes}
            edges={edges}
            run={run}
            onChange={updateParams}
            onDelete={deleteNode}
          />
        </div>
      </div>
    </TasksContext.Provider>
  )
}

export default function App() {
  return (
    <ReactFlowProvider>
      <Editor />
    </ReactFlowProvider>
  )
}
