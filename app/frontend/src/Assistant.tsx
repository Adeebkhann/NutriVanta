import { Sparkles, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { Account } from './api'
import Dietitian from './screens/Dietitian'

// 'nuti' (shown as "Animated"): the orb button with a soft pulse. 'clean': the plain button.
export type AssistantStyle = 'clean' | 'nuti' | 'off'
const KEY = 'nv-assistant'
export const getAssistantStyle = (): AssistantStyle => (localStorage.getItem(KEY) as AssistantStyle) || 'nuti'
export const setAssistantStyle = (s: AssistantStyle) => { localStorage.setItem(KEY, s); window.dispatchEvent(new Event('nv-assistant-style')) }


export default function Assistant({ account, refreshAccount, hidden }: { account: Account | undefined; refreshAccount: () => void; hidden: boolean }) {
  const [style, setStyle] = useState<AssistantStyle>(getAssistantStyle)
  const [open, setOpen] = useState(false)
  const [nudge, setNudge] = useState('')
  const launcher = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLElement>(null)
  const nudged = useRef(false)

  useEffect(() => {
    const restyle = () => setStyle(getAssistantStyle())
    const show = () => setOpen(true)
    // At most one nudge a visit, and never when the assistant is open or hidden.
    const suggest = (e: Event) => { if (!nudged.current) { nudged.current = true; setNudge((e as CustomEvent<string>).detail) } }
    addEventListener('nv-assistant-style', restyle); addEventListener('nv-open-assistant', show); addEventListener('nv-nudge', suggest)
    return () => { removeEventListener('nv-assistant-style', restyle); removeEventListener('nv-open-assistant', show); removeEventListener('nv-nudge', suggest) }
  }, [])
  useEffect(() => {
    if (open) { setNudge(''); panel.current?.focus() }
  }, [open])
  useEffect(() => { if (hidden) setOpen(false) }, [hidden])
  const close = () => { setOpen(false); launcher.current?.focus() }

  if (style === 'off' && !open) return null
  return (
    <>
      {open && <div className="scrim" onClick={close} aria-hidden />}
      {open && (
        <aside className="assistant-panel" ref={panel} tabIndex={-1} role="dialog" aria-label="AI Dietitian chat"
          onKeyDown={e => { if (e.key === 'Escape') close() }}>
          <header><strong><i className="orb sm" aria-hidden /> AI Dietitian</strong>
            <button type="button" className="icon-btn" aria-label="Close chat" onClick={close}><X size={18} aria-hidden /></button></header>
          <div className="assistant-body"><Dietitian embedded account={account} refreshAccount={refreshAccount} /></div>
          <p className="fine assistant-foot">AI can be wrong. I only suggest; nothing changes until you say yes.</p>
        </aside>
      )}
      {!hidden && !open && style !== 'off' && <>
        {nudge && (
          <div className="nuti-nudge" role="status">{nudge}
            <button type="button" onClick={() => setOpen(true)}>Show me options</button>
            <button type="button" onClick={() => setNudge('')}>Not now</button></div>
        )}
        <div className="assistant-dock">
          <button ref={launcher} type="button" className={`assistant-fab ${style === 'nuti' ? 'alive' : ''}`} onClick={() => setOpen(true)} aria-label="Ask the AI Dietitian">
            <span className="orb" aria-hidden><Sparkles size={16} /></span><span className="fab-label">Ask the Dietitian</span>{nudge && <i className="dot" aria-hidden />}
          </button>
        </div>
      </>}
    </>
  )
}
