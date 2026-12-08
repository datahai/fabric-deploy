import type { PipelineFile, RunState, TaskDef } from './types'

async function json<T>(r: Response): Promise<T> {
  if (!r.ok) {
    const body = await r.json().catch(() => ({}))
    throw new Error(body.detail ?? `${r.status} ${r.statusText}`)
  }
  if (!(r.headers.get('content-type') ?? '').includes('json')) {
    throw new Error(`Expected JSON from ${r.url} but got ${r.headers.get('content-type') ?? 'no content type'}`)
  }
  return r.json()
}

export const api = {
  health: () => fetch('/api/health').then((r) => json<{ ok: boolean; mock: boolean }>(r)),
  tasks: () => fetch('/api/tasks').then((r) => json<TaskDef[]>(r)),
  startRun: (pipeline: PipelineFile, dry_run: boolean) =>
    fetch('/api/runs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pipeline, dry_run }),
    }).then((r) => json<RunState>(r)),
  getRun: (id: string) => fetch(`/api/runs/${id}`).then((r) => json<RunState>(r)),
}
