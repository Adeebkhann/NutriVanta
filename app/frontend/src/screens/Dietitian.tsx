import { Cooking } from '../art'
import { Apple, ArrowUp, CalendarDays, History, Lightbulb, MessageSquarePlus, Shuffle, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { dietitianApi, type Account, type ChatMessage, type DietitianState } from '../api'
import { EnergyEstimate } from '../assessment'
import { Failure, Skeleton } from '../ui'
import ThreadList from '../ThreadList'
import { threadsApi } from '../api'

/* A new answer appears word by word. The whole text is in the page at once (so reading, copying and tests see all of it);
   only the fade-in of each word is staggered, and it is skipped when reduced motion is requested. */
function Words({ text }: { text: string }) {
  const parts = text.split(/(\s+)/)
  const count = parts.filter(p => p.trim()).length
  const step = Math.min(34, 2600 / Math.max(count, 1))
  let n = 0
  return <>{parts.map((p, i) => p.trim() ? <span key={i} className="w" style={{ animationDelay: `${n++ * step}ms` }}>{p}</span> : p)}</>
}

/* Types example questions into the empty message box, one after another; a still first line when motion is reduced. */
export function useTypewriter(lines: string[], on: boolean) {
  const [text, setText] = useState(lines[0])
  useEffect(() => {
    if (!on || matchMedia('(prefers-reduced-motion: reduce)').matches) { setText(lines[0]); return }
    let i = 0, j = 0, erasing = false, t = 0
    const step = () => {
      const line = lines[i]
      if (!erasing) {
        j++; setText(line.slice(0, j))
        if (j === line.length) { erasing = true; t = window.setTimeout(step, 1800); return }
        t = window.setTimeout(step, 42)
      } else {
        j--; setText(line.slice(0, j))
        if (j === 0) { erasing = false; i = (i + 1) % lines.length; t = window.setTimeout(step, 350); return }
        t = window.setTimeout(step, 20)
      }
    }
    t = window.setTimeout(step, 600)
    return () => clearTimeout(t)
  }, [on])
  return text || ' '
}

const EXAMPLES = ['Ask about a food, or about your plan', 'Try: protein in 100 g of paneer', 'Try: swap my dinner on day 2', 'Try: why did you pick this lunch?']

const Bubble = ({ m, typed }: { m: ChatMessage; typed?: boolean }) => (
  <div className={`chat-msg ${m.role}`}>
    <span className="who">{m.role === 'user' ? 'You' : 'AI Dietitian'}</span>
    {typed ? <Words text={m.content} /> : m.content}
    {m.blocks?.map((b, i) => (
      <div key={i}>
        <strong>{b.title}</strong>
        <table>
          <thead><tr>{b.columns.map(c => <th key={c} scope="col">{c}</th>)}</tr></thead>
          <tbody>{b.rows.map((r, n) => <tr key={n}>{r.map((v, k) => <td key={k}>{v}</td>)}</tr>)}</tbody>
        </table>
        {b.notes?.map(n => <span key={n} className="fine" style={{ display: 'block', color: 'inherit' }}>{n}</span>)}
      </div>
    ))}
  </div>
)

export default function Dietitian({ account, refreshAccount, embedded = false }: { account: Account | undefined; refreshAccount: () => void; embedded?: boolean }) {
  const [state, setState] = useState<DietitianState | null>(null)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [pending, setPending] = useState<string | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  const [error, setError] = useState('')
  const log = useRef<HTMLDivElement>(null)
  const latest = useRef(0)
  const [history, setHistory] = useState(false)
  const [version, setVersion] = useState(0)
  const typed = useTypewriter(EXAMPLES, embedded && !!state && state.profile_summary.missing_fields.length === 0)
  const typedFrom = useRef(Infinity)  // messages from this index on were written in this visit and appear word by word

  const load = async () => {
    const n = ++latest.current
    try {
      const next = await dietitianApi.state()
      if (n === latest.current) { setState(next); setError('') }
    } catch (e) { if (n === latest.current) setError((e as Error).message) }
  }
  useEffect(() => { void load() }, [account?.profile])
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight }) }, [state?.consultation.messages.length, pending])

  const changed = () => { typedFrom.current = Infinity; setHistory(false); setVersion(v => v + 1); void load() }
  const run = async (work: () => Promise<unknown>) => {
    if (busy) return false
    setBusy(true); setError('')
    try { await work(); await load(); return true } catch (e) { setError((e as Error).message); return false } finally { setBusy(false) }
  }
  const send = async (text: string) => {
    const message = text.trim()
    if (!message || busy) return
    setFailed(null); setPending(message)
    typedFrom.current = state?.consultation.messages.length ?? Infinity
    const ok = await run(async () => { await dietitianApi.consult(message); setInput(''); refreshAccount() })
    if (!ok) setFailed(message)
    setPending(null)
  }

  if (!state) return error ? <Failure message={error} retry={() => void load()} /> : <Skeleton label="Opening your dietitian" cards={2} />

  const { assessment: a, profile_summary: p, plan_draft: draft, plan_approved: approved } = state
  const canAssess = p.has_profile && (a.status === 'estimate' || a.status === 'clinician')
  const messages = state.consultation.messages
  const hasPlan = Boolean(draft || approved)
  const chips = state.pending
    ? ['Yes, make that change', 'No, keep it']
    : [
      ...(state.focus ? ['Why did you suggest this?', 'How much protein does this meal provide?', 'Can I replace this with another Indian dish?']
        : hasPlan ? ['Why did you suggest dinner on day 1?', 'Replace dinner on day 2'] : p.has_profile ? ['Draft my 7-day plan'] : []),
      'How much protein is in 100 g of paneer?',
    ]

  return (
    <section className={embedded ? 'chat-embedded' : 'page-shell'}>
      {!embedded && <header className="page-head">
        <p className="eyebrow">Your personal nutrition assistant</p>
        <h1>AI Dietitian</h1>
        <p className="lede">Ask about food, or about your plan.</p>
      </header>}

      {state.needs_reassessment && (
        <div className="panel panel-caution" role="status">
          <p><strong>Your profile changed.</strong> Your approved plan is kept as it is. Review the assessment again, then draft a new plan if you want one.</p>
        </div>
      )}
      {error && (
        <div className="panel panel-caution" role="alert">
          <p>{error}</p>
          {failed && <button type="button" className="btn secondary small" onClick={() => void send(failed)} disabled={busy}>Retry that message</button>}
        </div>
      )}

      <div className={embedded ? undefined : 'dietitian-layout with-rail'}>
        {!embedded && <aside className="card thread-rail" aria-label="Chat history"><ThreadList current={messages.length} version={version} onChanged={changed} /></aside>}
        <section className={embedded ? 'chat-card' : 'card chat-card'} aria-label="Consultation">
          {embedded && (
            <div className="chat-bar">
              <button type="button" className={`chip ${history ? 'on' : ''}`} aria-pressed={history} onClick={() => setHistory(h => !h)}><History size={16} aria-hidden />History</button>
              <button type="button" className="chip" disabled={messages.length === 0} onClick={() => void threadsApi.start().then(changed)}><MessageSquarePlus size={16} aria-hidden />New chat</button>
            </div>
          )}
          {embedded && history ? <ThreadList current={messages.length} version={version} onChanged={changed} /> : <>
          {!embedded && <h2>Consultation</h2>}
          <div className="chat-log" ref={log} role="log" aria-live="polite" aria-label="Conversation" tabIndex={0}>
            <div className="chat-msg assistant"><span className="who">AI Dietitian</span>{state.opening}</div>
            {messages.map((m, i) => <Bubble key={i} m={m} typed={m.role === 'assistant' && i >= typedFrom.current} />)}
            {pending && <div className="chat-msg user"><span className="who">You</span>{pending}</div>}
            {embedded && messages.length === 0 && !pending && chips.length > 0 && (
              <div className="starters" aria-label="Ways to start">
                {chips.slice(0, 4).map((c, i) => { const Icon = [CalendarDays, Shuffle, Apple, Lightbulb][i % 4]
                  return <button key={c} type="button" className="starter" disabled={busy} onClick={() => void send(c)} style={{ animationDelay: `${i * 70}ms` }}>
                    <span className="st-ico"><Icon size={18} aria-hidden /></span><span>{c}</span></button> })}
              </div>
            )}
            {pending && busy && <div className="chat-msg assistant" role="status"><span className="who">AI Dietitian</span>{embedded ? <span className="typing" aria-hidden><i /><i /><i /></span> : <Cooking size={64} />} Thinking…</div>}
          </div>
          {embedded && busy && <i className="busy-line" aria-hidden />}
          <div className={embedded && messages.length === 0 && !pending ? 'suggest hide' : 'suggest'} aria-label="Suggestions">
            {chips.map(c => <button key={c} type="button" className="chip" disabled={busy} onClick={() => void send(c)}>{c}</button>)}
          </div>
          <form className="chat-form composer" onSubmit={e => { e.preventDefault(); void send(input) }}>
            <span className="cm-lead" aria-hidden><Sparkles size={18} /></span>
            <input type="text" value={input} maxLength={300} onChange={e => setInput(e.target.value)} disabled={busy}
              placeholder={p.missing_fields.length ? 'For example: I am 34, female, 160 cm, 70 kg' : embedded ? typed : 'Ask about a food, or about your plan'}
              aria-label="Message to the AI Dietitian" />
            {input.trim() && !busy && <kbd className="cm-hint" aria-hidden>Enter ↵</kbd>}
            <button type="submit" className={input.length > 270 ? 'send near' : 'send'} aria-label="Send" disabled={busy || !input.trim()}>
              <svg className="cm-ring" viewBox="0 0 44 44" aria-hidden><circle cx="22" cy="22" r="20" style={{ strokeDashoffset: 125.7 * (1 - Math.min(1, input.length / 300)) }} /></svg>
              <ArrowUp size={18} aria-hidden />
            </button>
          </form>
          </>}
        </section>

        {!embedded && <div className="stack">
          <section className="card" aria-label="What I know">
            <h2>What I know</h2>
            {p.has_profile ? (
              <dl className="facts">
                <div><dt>Food pattern</dt><dd>{p.diet}{p.eggs ? ', egg included' : ''}</dd></div>
                <div><dt>Location</dt><dd>{p.location || 'Not told'}</dd></div>
                <div><dt>Regions you prefer</dt><dd>{p.regions.join(', ') || 'None saved'}</dd></div>
                <div><dt>Never suggested</dt><dd>{[...p.excluded_cuisines, ...p.exclusions].join(', ') || 'Nothing saved'}</dd></div>
              </dl>
            ) : <p>No profile yet. <a href="#/profile">Set up My Profile</a> so I can estimate your needs and plan your week.</p>}
            {p.region_notes.map(n => <p key={n} className="fine">{n}</p>)}
            {p.has_profile && <p><a href="#/profile">Edit my profile</a></p>}
          </section>

          {p.has_profile && <EnergyEstimate a={a} />}
          {p.has_profile && (
            <section className="card" aria-label="Next step">
              <h2>Next step</h2>
              {canAssess && !state.assessment_reviewed && <>
                <p>Check the estimate above and its assumptions. If it looks reasonable, confirm it.</p>
                <button type="button" className="btn primary" disabled={busy} onClick={() => void run(dietitianApi.assess)}>Use this assessment</button>
              </>}
              {state.assessment_reviewed && <p className="status-chip">Assessment reviewed</p>}
              {a.status === 'needs_input' && <p>Tell me what is missing in the chat or in <a href="#/profile">My Profile</a>. I can still draft meals without a calorie target, but portions will not be sized.</p>}
              {a.status === 'withheld' && <p>No calorie figures are given for your profile. I can still suggest meals from the library without numbers.</p>}
              <div className="btn-row">
                <button type="button" className="btn primary" disabled={busy}
                  onClick={() => void run(async () => { await dietitianApi.generatePlan(); location.hash = '#/plan' })}>
                  <CalendarDays size={16} aria-hidden />{hasPlan ? 'Draft a new 7-day plan' : 'Draft my 7-day plan'}
                </button>
                {hasPlan && <a className="btn secondary" href="#/plan">Open My Diet Plan</a>}
              </div>
              {approved && <p className="fine">You have an approved plan. A new draft does not change it until you approve the new one.</p>}
            </section>
          )}
        </div>}
      </div>
    </section>
  )
}
