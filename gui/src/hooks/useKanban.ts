import { useState, useCallback } from 'react'
import type { Task, TasksData } from '../App'

const COLUMNS = ['backlog', 'in_progress', 'evaluating', 'improving', 'done', 'blocked'] as const
export type KanbanColumn = typeof COLUMNS[number]

const API = '/api'

export function useKanban(tasks: TasksData, onRefresh: () => void) {
  const [searchFilter, setSearchFilter] = useState('')

  const getColumnTasks = useCallback(
    (column: KanbanColumn): Task[] => {
      return tasks.tasks
        .filter(t => t.status === column)
        .filter(t =>
          !searchFilter ||
          t.title.toLowerCase().includes(searchFilter.toLowerCase()) ||
          t.description?.toLowerCase().includes(searchFilter.toLowerCase())
        )
        .sort((a, b) => a.priority - b.priority)
    },
    [tasks, searchFilter],
  )

  const moveTask = useCallback(
    async (taskId: string, newStatus: KanbanColumn) => {
      await fetch(`${API}/tasks/${taskId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: newStatus }),
      })
      onRefresh()
    },
    [onRefresh],
  )

  const addTask = useCallback(
    async (title: string, description: string, priority: number) => {
      await fetch(`${API}/tasks`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, description, priority }),
      })
      onRefresh()
    },
    [onRefresh],
  )

  const deleteTask = useCallback(
    async (taskId: string) => {
      await fetch(`${API}/tasks/${taskId}`, { method: 'DELETE' })
      onRefresh()
    },
    [onRefresh],
  )

  return {
    columns: COLUMNS,
    getColumnTasks,
    moveTask,
    addTask,
    deleteTask,
    searchFilter,
    setSearchFilter,
  }
}
