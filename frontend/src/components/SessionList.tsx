import { useState, type FormEvent } from 'react'
import type { Session } from '../types/session'

type Props = {
  sessions: Session[]
  activeId: string | null
  onSelect: (id: string) => void
  onCreate: () => void
  onRename: (id: string, title: string) => Promise<void>
  onDelete: (id: string) => Promise<void>
}

export function SessionList({
  sessions,
  activeId,
  onSelect,
  onCreate,
  onRename,
  onDelete,
}: Props) {
  const [menuId, setMenuId] = useState<string | null>(null)
  const [renameTarget, setRenameTarget] = useState<Session | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Session | null>(null)
  const [renameValue, setRenameValue] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const displayName = (session: Session) => session.title || session.last_intent || '新对话'

  const openRename = (session: Session) => {
    setMenuId(null)
    setError('')
    setRenameTarget(session)
    setRenameValue(displayName(session))
  }

  const submitRename = async (event: FormEvent) => {
    event.preventDefault()
    const title = renameValue.trim()
    if (!renameTarget || !title) return
    setSubmitting(true)
    setError('')
    try {
      await onRename(renameTarget.id, title)
      setRenameTarget(null)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '修改名称失败')
    } finally {
      setSubmitting(false)
    }
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    setSubmitting(true)
    setError('')
    try {
      await onDelete(deleteTarget.id)
      setDeleteTarget(null)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '删除对话失败')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">A</span><strong>ActMind</strong></div>
        <button className="new-session" onClick={onCreate}>＋ 新建对话</button>
        <div className="session-items">
          {sessions.map((session) => (
            <div className={`session-row ${activeId === session.id ? 'active' : ''}`} key={session.id}>
              <button className="session-item" onClick={() => onSelect(session.id)}>
                <span>{displayName(session)}</span>
                <small>{session.status === 'active' ? '进行中' : '已结束'}</small>
              </button>
              <button
                className="session-more"
                aria-label={`更多操作：${displayName(session)}`}
                aria-expanded={menuId === session.id}
                onClick={() => setMenuId(menuId === session.id ? null : session.id)}
              >
                <span aria-hidden="true">•••</span>
              </button>
              {menuId === session.id && (
                <div className="session-menu" role="menu">
                  <button role="menuitem" onClick={() => openRename(session)}>修改名称</button>
                  <button
                    className="danger-menu-item"
                    role="menuitem"
                    onClick={() => { setMenuId(null); setError(''); setDeleteTarget(session) }}
                  >
                    删除对话
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      </aside>

      {renameTarget && (
        <div className="modal-backdrop" role="presentation">
          <section className="dialog-card" role="dialog" aria-modal="true" aria-labelledby="rename-title">
            <h2 id="rename-title">修改对话名称</h2>
            <p>输入一个便于识别的对话名称。</p>
            <form onSubmit={submitRename}>
              <input
                aria-label="对话名称"
                autoFocus
                maxLength={120}
                value={renameValue}
                onChange={(event) => setRenameValue(event.target.value)}
              />
              {error && <div className="dialog-error">{error}</div>}
              <div className="dialog-actions">
                <button type="button" onClick={() => setRenameTarget(null)} disabled={submitting}>取消</button>
                <button className="dialog-primary" disabled={submitting || !renameValue.trim()}>
                  {submitting ? '保存中…' : '保存'}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      {deleteTarget && (
        <div className="modal-backdrop" role="presentation">
          <section className="dialog-card" role="dialog" aria-modal="true" aria-labelledby="delete-title">
            <h2 id="delete-title">删除对话？</h2>
            <p>“{displayName(deleteTarget)}”及其中的全部消息将被永久删除，此操作无法撤销。</p>
            {error && <div className="dialog-error">{error}</div>}
            <div className="dialog-actions">
              <button onClick={() => setDeleteTarget(null)} disabled={submitting}>取消</button>
              <button className="dialog-danger" onClick={confirmDelete} disabled={submitting}>
                {submitting ? '删除中…' : '删除'}
              </button>
            </div>
          </section>
        </div>
      )}
    </>
  )
}
