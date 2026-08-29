export type ApiError = {
  code: string
  message: string
  trace_id?: string
}

export type User = {
  id: string
  username: string
}

export type LoginResponse = {
  access_token: string
  token_type: string
  expires_in: number
  user: User
}

