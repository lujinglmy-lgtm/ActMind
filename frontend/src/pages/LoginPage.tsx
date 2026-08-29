import { useState, type FormEvent } from 'react'
import { login } from '../services/auth'

type Props = { onSuccess: () => void }

export function LoginPage({ onSuccess }: Props) {
  const [username, setUsername] = useState('demo')
  const [password, setPassword] = useState('demo123456')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      await login(username, password)
      onSuccess()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '登录失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-logo">A</div>
        <p className="eyebrow">MULTI-AGENT SERVICE</p>
        <h1>登录 ActMind</h1>
        <p className="muted">进入智能客服工作台</p>
        <form onSubmit={submit}>
          <label>用户名<input value={username} onChange={(e) => setUsername(e.target.value)} /></label>
          <label>密码<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
          {error && <div className="form-error">{error}</div>}
          <button className="primary-button" disabled={loading}>{loading ? '登录中…' : '登录'}</button>
        </form>
      </section>
    </main>
  )
}

