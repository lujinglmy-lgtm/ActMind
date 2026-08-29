export type Session = {
  id: string
  title: string | null
  status: 'active' | 'closed'
  current_agent: string | null
  last_intent: string | null
  created_at: string
  updated_at: string
}

export type Message = {
  id: string
  role: 'user' | 'assistant'
  content: string
  agent_name: string | null
  intent: string | null
  trace_id: string | null
  created_at: string
}

export type SessionDetail = Session & { messages: Message[] }

