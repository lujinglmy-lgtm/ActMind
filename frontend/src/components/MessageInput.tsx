import { useState, type KeyboardEvent } from 'react'

type Props = { disabled: boolean; onSend: (value: string) => void }

export function MessageInput({ disabled, onSend }: Props) {
  const [value, setValue] = useState('')
  const submit = () => {
    const text = value.trim()
    if (!text || disabled) return
    setValue('')
    onSend(text)
  }
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      submit()
    }
  }
  return (
    <div className="composer">
      <textarea
        value={value}
        onChange={(event) => setValue(event.target.value)}
        onKeyDown={onKeyDown}
        placeholder="输入你的问题，Enter发送，Shift+Enter换行"
        disabled={disabled}
        rows={1}
      />
      <button onClick={submit} disabled={disabled || !value.trim()}>发送</button>
    </div>
  )
}

