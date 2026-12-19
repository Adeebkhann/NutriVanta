import { useState } from 'react'
import { api, dietitianApi } from '../api'
import { Failure, useLoad } from '../ui'

export default function Settings() {
  const options = useLoad(() => api.libraryOptions(), 'settings-options')
  const [msg, setMsg] = useState('')
  const [confirm, setConfirm] = useState(false)
  const clear = async () => {
    try { await dietitianApi.clear(); setMsg('Your AI Dietitian history, plans and records are cleared. Your profile is kept.'); setConfirm(false) }
    catch (e) { setMsg((e as Error).message) }
  }
  const o = options.data
  return (
    <section className="page-shell">
      <header className="page-head">
        <p className="eyebrow">Application</p>
        <h1>Settings</h1>
        <p className="lede">Data sources, what is stored, and clearing it.</p>
      </header>
      <div className="card">
        <h2>Recipe library</h2>
        {options.error && <Failure message={options.error} retry={options.retry} />}
        {o && <p>{o.total.toLocaleString('en-IN')} recipes, of which {o.with_nutrition.toLocaleString('en-IN')} have a nutrition estimate and {o.with_photo.toLocaleString('en-IN')} have a photo. Counts are read live from the library.</p>}
        <p>Nutrition composition data comes from USDA SR Legacy and UK CoFID tables. Recipes come from Wikibooks Cookbook (CC BY-SA 4.0), first-party keto specifications and Forkue (CC-BY-4.0). <a href="#/sources">View the full source register</a></p>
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
