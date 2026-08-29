const API_BASE = import.meta.env.VITE_API_BASE ?? '/api/v1'

export function getToken(): string | null {
  return sessionStorage.getItem('actmind_token')
}

export function setToken(token: string): void {
  sessionStorage.setItem('actmind_token', token)
}

export function clearToken(): void {
  sessionStorage.removeItem('actmind_token')
  sessionStorage.removeItem('actmind_user')
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken()
  const headers = new Headers(init.headers)
  headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers })
  if (response.status === 401) clearToken()
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(body?.error?.message ?? `请求失败：${response.status}`)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export { API_BASE }
