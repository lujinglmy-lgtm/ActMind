import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { SessionList } from './SessionList'
import type { Session } from '../types/session'


const session: Session = {
  id: 'session_test',
  title: '退款问题',
  status: 'active',
  current_agent: 'order_agent',
  last_intent: '订单售后.退款进度',
  created_at: '2026-08-23T00:00:00Z',
  updated_at: '2026-08-23T00:00:00Z',
}


describe('SessionList', () => {
  it('always renders a menu trigger for every conversation', () => {
    render(
      <SessionList
        sessions={[session]}
        activeId={session.id}
        onSelect={vi.fn()}
        onCreate={vi.fn()}
        onRename={vi.fn()}
        onDelete={vi.fn()}
      />,
    )
    expect(screen.getByRole('button', { name: '更多操作：退款问题' })).toBeVisible()
  })

  it('opens the rename dialog from the menu', () => {
    render(
      <SessionList
        sessions={[session]}
        activeId={session.id}
        onSelect={vi.fn()}
        onCreate={vi.fn()}
        onRename={vi.fn()}
        onDelete={vi.fn()}
      />,
    )
    fireEvent.click(screen.getByRole('button', { name: '更多操作：退款问题' }))
    fireEvent.click(screen.getByRole('menuitem', { name: '修改名称' }))
    expect(screen.getByRole('dialog', { name: '修改对话名称' })).toBeVisible()
    expect(screen.getByRole('textbox', { name: '对话名称' })).toHaveValue('退款问题')
  })
})

