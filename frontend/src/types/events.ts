export type RouteEvent = {
  intent: string
  secondary_intents: string[]
  agent: string
  confidence: number
  source: 'pattern' | 'embedding' | 'llm'
  requires_clarification: boolean
}

export type AgentStatusEvent = {
  stage: 'planning' | 'calling_tool' | 'observing' | 'fallback'
  message: string
  tool: string | null
  step: number
}

export type StreamHandlers = {
  onStart?: (data: { trace_id: string }) => void
  onRoute?: (data: RouteEvent) => void
  onAgentStatus?: (data: AgentStatusEvent) => void
  onDelta?: (data: { content: string }) => void
  onComplete?: (data: { message_id: string; trace_id: string }) => void
  onError?: (data: { code: string; message: string; trace_id?: string }) => void
}
