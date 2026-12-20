import { MessageSquarePlus, Search, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { threadsApi, type ThreadItem } from './api'

const ago = (t: number) => {
  const m = Math.round((Date.now() / 1000 - t) / 60)
  return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`
}

// Earlier conversations: search them, reopen one, start a new chat. The conversation in progress is saved when you start another.
export default function ThreadList({ current, version, onChanged }: { current: number; version: number; onChanged: () => void }) {
  const [items, setItems] = useState<ThreadItem[]>([])
  const [q, setQ] = useState('')
  const [error, setError] = useState('')
  useEffect(() => { threadsApi.list().then(r => setItems(r.threads), e => setError((e as Error).message)) }, [version])
  const run = async (work: () => Promise<unknown>) => { try { setError(''); await work(); onChanged() } catch (e) { setError((e as Error).message) } }
  const shown = items.filter(t => t.title.toLowerCase().includes(q.trim().toLowerCase()))
  return (
    <div className="threads">
      <button type="button" className="btn primary new-chat" disabled={current === 0} onClick={() => void run(threadsApi.start)}><MessageSquarePlus size={18} aria-hidden />New chat</button>
      <label className="thread-search"><Search size={16} aria-hidden /><span className="sr-only">Search your chats</span>
        <input type="search" value={q} maxLength={60} placeholder="Search your chats" onChange={e => setQ(e.target.value)} /></label>
      {error && <p className="fine" role="alert">{error}</p>}
      <p className="mini-title">History</p>
      {shown.length === 0
        ? <p className="fine">{items.length === 0 ? 'Earlier chats appear here.' : 'No chat matches.'}</p>
        : <ul>{shown.map(t => (
          <li key={t.id}>
            <button type="button" className="thread" onClick={() => void run(() => threadsApi.open(t.id))}>
              <span>{t.title}</span><small>{ago(t.updated)} · {t.count} messages</small></button>
            <button type="button" className="icon-btn ghost" aria-label={`Delete chat: ${t.title}`} onClick={() => void run(() => threadsApi.remove(t.id))}><Trash2 size={16} aria-hidden /></button>
          </li>))}</ul>}
    </div>
  )
}
