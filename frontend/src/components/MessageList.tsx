import type { AgentStatusEvent, RouteEvent } from '../types/events'
import type { Message } from '../types/session'

type Props = {
  messages: Message[]
  streaming: string
  route: RouteEvent | null
  agentStatus: AgentStatusEvent | null
}

export function MessageList({ messages, streaming, route, agentStatus }: Props) {
  if (!messages.length && !streaming && !agentStatus) {
    return (
      <div className="empty-state">
        <div className="empty-logo">A</div>
        <h2>你好，我是 ActMind</h2>
        <p>可以咨询药品知识、订单物流和退款售后。</p>
      </div>
    )
  }
  return (
    <div className="messages">
      {messages.map((message) => (
        <div className={`message-row ${message.role}`} key={message.id}>
          <div className="avatar">{message.role === 'user' ? '你' : 'A'}</div>
          <div className="bubble">
            {message.content}
            {message.role === 'assistant' && message.intent && (
              <small className="message-meta">{message.intent}</small>
            )}
          </div>
        </div>
      ))}
      {agentStatus && !streaming && (
        <div className="agent-progress" role="status">
          <span className="progress-dot" />
          <span>{agentStatus.message}</span>
        </div>
      )}
      {streaming && (
        <div className="message-row assistant">
          <div className="avatar">A</div>
          <div className="bubble">
            {streaming}<span className="cursor" />
            {route && (
              <small className="message-meta">
                {route.agent} · {route.intent} · {route.source} · {(route.confidence * 100).toFixed(0)}%
              </small>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
