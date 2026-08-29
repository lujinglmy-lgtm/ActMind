import { api, setToken } from './api'
import type { LoginResponse } from '../types/api'

export async function login(username: string, password: string): Promise<LoginResponse> {
  const response = await api<LoginResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
  setToken(response.access_token)
  sessionStorage.setItem('actmind_user', JSON.stringify(response.user))
  return response
}

