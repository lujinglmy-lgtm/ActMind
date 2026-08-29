import { useEffect, useRef, useState } from 'react'
import { SessionList } from '../components/SessionList'
import { MessageInput } from '../components/MessageInput'
import { MessageList } from '../components/MessageList'
import { clearToken } from '../services/api'
import { streamMessage } from '../services/chatStream'
import {
  createSession,
  deleteSession,
  getSession,
  listSessions,
  renameSession,
} from '../services/sessions'
import type { AgentStatusEvent, RouteEvent } from '../types/events'
import type { Message, Session } from '../types/session'

type Props = { onLogout: () => void }

export function ChatPage({ onLogout }: Props) {
  const [sessions, setSessions] = useState<Session[]>([])
  const [activeId, setActiveId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [streaming, setStreaming] = useState('')
  const [route, setRoute] = useState<RouteEvent | null>(null)
  const [agentStatus, setAgentStatus] = useState<AgentStatusEvent | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const controller = useRef<AbortController | null>(null)

  const refreshSessions = async () => setSessions(await listSessions())
  const openSession = async (id: string) => {
    controller.current?.abort()
    const detail = await getSession(id)
    setActiveId(id)
    setMessages(detail.messages)
    setStreaming('')
    setRoute(null)
    setAgentStatus(null)
  }
  const addSession = async () => {
    const created = await createSession()
    await refreshSessions()
    await openSession(created.id)
  }
  const renameConversation = async (id: string, title: string) => {
    await renameSession(id, title)
    await refreshSessions()
  }
  const deleteConversation = async (id: string) => {
    await deleteSession(id)
    if (activeId === id) {
      controller.current?.abort()
      setActiveId(null)
      setMessages([])
      setStreaming('')
      setRoute(null)
      setAgentStatus(null)
    }
    await refreshSessions()
  }

  useEffect(() => {
    refreshSessions().catch((reason) => setError(String(reason)))
    return () => controller.current?.abort()
  }, [])

  const send = async (content: string) => {
    let sessionId = activeId
    if (!sessionId) {
      const created = await createSession()
      sessionId = created.id
      setActiveId(sessionId)
    }
    const temp: Message = {
      id: `temp-${Date.now()}`,
      role: 'user', content, agent_name: null, intent: null, trace_id: null,
      created_at: new Date().toISOString(),
    }
    setMessages((current) => [...current, temp])
    setStreaming('')
    setRoute(null)
    setAgentStatus(null)
    setError('')
    setBusy(true)
    controller.current = new AbortController()
    try {
      await streamMessage(sessionId, content, {
        onRoute: setRoute,
        onAgentStatus: setAgentStatus,
        onDelta: ({ content: delta }) => {
          setAgentStatus(null)
          setStreaming((current) => current + delta)
        },
        onComplete: () => setAgentStatus(null),
        onError: ({ message }) => {
          setAgentStatus(null)
          setError(message)
        },
      }, controller.current.signal)
      const detail = await getSession(sessionId)
      setMessages(detail.messages)
      setStreaming('')
      await refreshSessions()
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) {
        setError(reason instanceof Error ? reason.message : '发送失败')
      }
    } finally {
      setBusy(false)
    }
  }

  const logout = () => {
    clearToken()
    onLogout()
  }

  return (
    <div className="app-shell">
      <SessionList
        sessions={sessions}
        activeId={activeId}
        onSelect={openSession}
        onCreate={addSession}
        onRename={renameConversation}
        onDelete={deleteConversation}
      />
      <main className="chat-main">
        <header className="chat-header">
          <div className="header-status">
            <strong>智能客服</strong><span className="online">在线</span>
            {route && (
              <span className="route-chip">
                {route.agent} · {route.intent} · {route.source} · {(route.confidence * 100).toFixed(0)}%
              </span>
            )}
          </div>
          <button className="text-button" onClick={logout}>退出登录</button>
        </header>
        <section className="conversation">
          <MessageList
            messages={messages}
            streaming={streaming}
            route={route}
            agentStatus={agentStatus}
          />
        </section>
        {error && <div className="chat-error">{error}</div>}
        <MessageInput disabled={busy} onSend={send} />
      </main>
    </div>
  )
}
