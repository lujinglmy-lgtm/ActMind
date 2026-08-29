import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { MessageList } from './MessageList'


describe('MessageList', () => {
  it('shows a safe agent execution status without internal details', () => {
    render(
      <MessageList
        messages={[]}
        streaming=""
        route={null}
        agentStatus={{
          stage: 'calling_tool',
          message: '正在查询物流信息',
          tool: 'get_logistics',
          step: 2,
        }}
      />,
    )
    expect(screen.getByRole('status')).toHaveTextContent('正在查询物流信息')
    expect(screen.queryByText('get_logistics')).not.toBeInTheDocument()
  })
})
