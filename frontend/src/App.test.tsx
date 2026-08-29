import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'

import App from './App'


describe('App', () => {
  beforeEach(() => sessionStorage.clear())

  it('shows the login page when no token exists', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: '登录 ActMind' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '登录' })).toBeEnabled()
  })
})

