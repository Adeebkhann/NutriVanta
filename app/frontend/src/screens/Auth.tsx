import { useState } from 'react'
import { authApi, type Me } from '../api'
import { Mark, Wordmark } from '../art'

export default function Auth({ mode, onDone }: { mode: 'login' | 'register'; onDone: (me: Me) => void }) {
  const register = mode === 'register'
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true); setError('')
    try { onDone(register ? await authApi.register(username, password, name) : await authApi.login(username, password)) }
    catch (err) { setError((err as Error).message) }
    setBusy(false)
  }
  return (
    <div className="auth-page">
      <aside className="auth-art" aria-hidden="true">
        <p className="auth-quote">Healthy food, planned around you.</p>
        <img className="a1" src="/recipe-images/p00241.jpg" alt="" /><img className="a2" src="/recipe-images/p00188.jpg" alt="" />
        <small>Photos: Radhikamprabhu82 (CC BY-SA 4.0); Sonja Pauen - Stanhopea (CC BY 2.0 de)</small>
      </aside>
      <main id="main" tabIndex={-1} className="auth-card card">
        <a className="brand" href="#/"><Mark /><Wordmark /></a>
        <h1>{register ? 'Create your account' : 'Welcome back'}</h1>
        <p className="lede">{register ? 'Your profile, plans and chats stay with your account.' : 'Sign in to open your plan.'}</p>
        <form onSubmit={e => void submit(e)} className="auth-form">
          {register && <label className="field"><span>Your name (optional)</span>
            <input type="text" value={name} maxLength={60} autoComplete="given-name" onChange={e => setName(e.target.value)} /></label>}
          <label className="field"><span>Username</span>
            <input type="text" value={username} required maxLength={40} autoComplete="username" autoCapitalize="none" onChange={e => setUsername(e.target.value)} /></label>
          <label className="field"><span>Password{register ? ' (8 or more characters)' : ''}</span>
            <input type="password" value={password} required maxLength={128} autoComplete={register ? 'new-password' : 'current-password'} onChange={e => setPassword(e.target.value)} /></label>
          {error && <p className="panel panel-caution" role="alert">{error}</p>}
          <button type="submit" className="btn primary" disabled={busy}>{register ? 'Create account' : 'Sign in'}</button>
        </form>
        <p className="fine">{register ? <>Already have an account? <a href="#/login">Sign in</a></> : <>New here? <a href="#/register">Create an account</a></>}</p>
        <p className="fine">Demonstration only: use made-up details, not real health information.</p>
      </main>
    </div>
  )
}
