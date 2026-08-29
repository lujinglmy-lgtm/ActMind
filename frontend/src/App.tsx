import { useState } from 'react'
import { getToken } from './services/api'
import { ChatPage } from './pages/ChatPage'
import { LoginPage } from './pages/LoginPage'

export default function App() {
  const [authenticated, setAuthenticated] = useState(Boolean(getToken()))
  return authenticated
    ? <ChatPage onLogout={() => setAuthenticated(false)} />
    : <LoginPage onSuccess={() => setAuthenticated(true)} />
}

