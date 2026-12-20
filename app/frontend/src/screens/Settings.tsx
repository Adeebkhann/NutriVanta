import { useState } from 'react'
import { api, dietitianApi } from '../api'
import { getAssistantStyle, setAssistantStyle, type AssistantStyle } from '../Assistant'

export default function Settings() {
  const [msg, setMsg] = useState('')
  const [confirm, setConfirm] = useState(false)
  const clear = async () => {
    try { await dietitianApi.clear(); setMsg('Your AI Dietitian history, plans and records are cleared. Your profile is kept.'); setConfirm(false) }
    catch (e) { setMsg((e as Error).message) }
  }
  const [look, setLook] = useState<AssistantStyle>(getAssistantStyle)
  return (
    <section className="page-shell">
      <header className="page-head">
        <p className="eyebrow">Application</p>
        <h1>Settings</h1>
        <p className="lede">Data sources, what is stored, and clearing it.</p>
      </header>
      <div className="card">
        <h2>Assistant</h2>
        <p>How the AI Dietitian appears on every screen. This is kept in this browser only.</p>
        <fieldset className="choice-row">
          <legend className="sr-only">Assistant style</legend>
          {([['nuti', 'Animated button'], ['clean', 'Simple button'], ['off', 'Hidden']] as const).map(([v, label]) => (
            <label key={v} className={`chip ${look === v ? 'on' : ''}`}>
              <input type="radio" name="assistant-style" className="sr-only" checked={look === v} onChange={() => { setLook(v); setAssistantStyle(v) }} />{label}
            </label>
          ))}
        </fieldset>
      </div>
      <div className="card">
        <h2>What is stored</h2>
        <p>Your profile, your conversation with the AI Dietitian, your plans and the meals you record are stored on this server against an anonymous browser cookie. Use synthetic or non-identifying details: this demo is not for real health data. The AI Dietitian is an AI, not a clinician.</p>
        {!confirm ? <button type="button" className="btn secondary" onClick={() => setConfirm(true)}>Clear my AI Dietitian history</button> : (
          <div className="btn-row"><span>This removes plans, records and chat. Continue?</span>
            <button type="button" className="btn primary" onClick={() => void clear()}>Yes, clear it</button>
            <button type="button" className="btn secondary" onClick={() => setConfirm(false)}>Cancel</button></div>
        )}
        {msg && <p role="status">{msg}</p>}
      </div>
    </section>
  )
}
