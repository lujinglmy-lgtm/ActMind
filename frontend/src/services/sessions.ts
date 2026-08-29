import { api } from './api'
import type { Session, SessionDetail } from '../types/session'

export const listSessions = () => api<Session[]>('/sessions')

export const createSession = (title?: string) =>
  api<Session>('/sessions', {
    method: 'POST',
    body: JSON.stringify({ title: title || null }),
  })

export const getSession = (id: string) => api<SessionDetail>(`/sessions/${id}`)

export const closeSession = (id: string) =>
  api<Session>(`/sessions/${id}/close`, { method: 'POST' })

export const renameSession = (id: string, title: string) =>
  api<Session>(`/sessions/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({ title }),
  })

export const deleteSession = (id: string) =>
  api<void>(`/sessions/${id}`, { method: 'DELETE' })
