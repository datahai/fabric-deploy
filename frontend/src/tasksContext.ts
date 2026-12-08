import { createContext, useContext } from 'react'
import type { TaskDef } from './types'

export const TasksContext = createContext<Record<string, TaskDef>>({})
export const useTasks = () => useContext(TasksContext)
