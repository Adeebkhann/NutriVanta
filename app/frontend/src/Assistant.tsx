import { Sparkles, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { Account } from './api'
import Dietitian from './screens/Dietitian'

// 'nuti' (shown as "Animated"): the orb button with a soft pulse. 'clean': the plain button.
export type AssistantStyle = 'clean' | 'nuti' | 'off'
const KEY = 'nv-assistant'
export const getAssistantStyle = (): AssistantStyle => (localStorage.getItem(KEY) as AssistantStyle) || 'nuti'
export const setAssistantStyle = (s: AssistantStyle) => { localStorage.setItem(KEY, s); window.dispatchEvent(new Event('nv-assistant-style')) }


const HINTS = ['Swap a meal', 'Check my protein', 'Plan my week', 'Explain a dish']

export default function Assistant({ account, refreshAccount, hidden }: { account: Account | undefined; refreshAccount: () => void; hidden: boolean }) {
  const [style, setStyle] = useState<AssistantStyle>(getAssistantStyle)
  const [open, setOpen] = useState(false)
  const [nudge, setNudge] = useState('')
  const launcher = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLElement>(null)
  const nudged = useRef(false)
  const [hint, setHint] = useState(0)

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
  // A rotating hint under the label; stops while the chat is open and when motion is reduced.
  useEffect(() => {
    if (open || hidden || style !== 'nuti' || matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const t = setInterval(() => setHint(h => (h + 1) % HINTS.length), 3600)
    return () => clearInterval(t)
  }, [open, hidden, style])
  // The button leans a little toward the pointer.
  const lean = (e: React.PointerEvent<HTMLButtonElement>) => {
    const r = e.currentTarget.getBoundingClientRect()
    e.currentTarget.style.setProperty('--tx', `${((e.clientX - r.left) / r.width - .5) * 10}px`)
    e.currentTarget.style.setProperty('--ty', `${((e.clientY - r.top) / r.height - .5) * 8}px`)
  }
  const settle = (e: React.PointerEvent<HTMLButtonElement>) => { e.currentTarget.style.removeProperty('--tx'); e.currentTarget.style.removeProperty('--ty') }
  const close = () => { setOpen(false); launcher.current?.focus() }
  useEffect(() => {  // Escape closes the chat even when focus has moved off a control that became disabled
    if (!open) return
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    addEventListener('keydown', key)
    return () => removeEventListener('keydown', key)
  }, [open])

  if (style === 'off' && !open) return null
  return (
    <>
      {open && <div className="scrim" onClick={close} aria-hidden />}
      {open && (
        <aside className="assistant-panel" ref={panel} tabIndex={-1} role="dialog" aria-label="AI Dietitian chat"
          onKeyDown={e => { if (e.key === 'Escape') close() }}>
          <header>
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
          <button ref={launcher} type="button" className={`assistant-fab ${style === 'nuti' ? 'alive' : ''}`} onClick={() => setOpen(true)} aria-label="Ask the AI Dietitian"
            onPointerMove={style === 'nuti' ? lean : undefined} onPointerLeave={style === 'nuti' ? settle : undefined}>
            <span className="orb" aria-hidden><i className="sat s1" /><i className="sat s2" /><Sparkles size={18} /></span>
            <span className="fab-text"><span className="fab-label">Ask the Dietitian</span>
              {style === 'nuti' && <small className="fab-hint" key={hint} aria-hidden>{HINTS[hint]}</small>}</span>{nudge && <i className="dot" aria-hidden />}
          </button>
        </div>
      </>}
    </>
  )
}
