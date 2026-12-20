import { Check, RefreshCw, Replace } from 'lucide-react'
import { motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { dietitianApi, type Card, type DietitianState, type DietWeek, type LogEntry, type LogStatus, type Meal, type MemoryView, type Portion, type Slot } from '../api'
import { Failure, Skeleton } from '../ui'
import { Photo } from './Library'

const SLOTS: Record<Slot, string> = { breakfast: 'Breakfast', lunch: 'Lunch', snack: 'Evening snack', dinner: 'Dinner' }
const ABBR: Record<Slot, string> = { breakfast: 'Bkf', lunch: 'Lun', snack: 'Snk', dinner: 'Din' }
const STEPS = [0.5, 1, 1.5, 2, 3]
// Which dish and portion each meal holds: what makes two plans the same plan.
const signature = (plan: DietWeek) => JSON.stringify(plan.days.map(d => d.meals.map(m => [m.slot, m.recipe?.id ?? null, m.portion?.servings ?? null])))
const kcal = (n: number | null | undefined) => n == null ? 'not known' : `${Math.round(n).toLocaleString('en-IN')} kcal`
const g = (n: number | null | undefined) => n == null ? 'not known' : `${Math.round(n)} g`
const dateOf = (plan: DietWeek, i: number) => {
  if (!plan.start_date) return ''
  const d = new Date(`${plan.start_date}T00:00:00`); d.setDate(d.getDate() + i)
  return d.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })
}
const compare = (t: NonNullable<DietWeek['days'][number]['day_totals']>) => {
  const c = t.comparison
  if (!c) return null
  const range = c.target[0] === c.target[1] ? kcal(c.target[0]) : `${c.target[0]}–${c.target[1]} kcal`
  if (c.status === 'unknown') return { tone: 'draft', text: `Cannot be compared with your estimate (${range}): only ${t.counted} of ${t.meals} meals have a nutrition estimate.` }
  if (c.status === 'close') return { tone: '', text: `Close to your estimate of ${range}.` }
  return { tone: 'warn', text: `${c.status === 'below' ? 'Below' : 'Above'} your estimate of ${range} by about ${Math.abs(Math.round(c.difference)).toLocaleString('en-IN')} kcal${t.counted < t.meals ? `, counting only ${t.counted} of ${t.meals} meals` : ''}.` }
}

function WeekChart({ plan }: { plan: DietWeek }) {
  const W = 340, H = 200, L = 34, B = 30, T = 16
  const bars = plan.days.map((d, i) => ({ i, e: d.day_totals?.energy ?? null, c: d.day_totals?.counted ?? 0, m: d.day_totals?.meals ?? d.meals.length }))
  const [lo, hi] = plan.target ?? [0, 0]
  const max = Math.max(hi * 1.25, ...bars.map(b => b.e ?? 0), 500)
  const y = (v: number) => T + (H - T - B) * (1 - v / max)
  const bw = (W - L - 10) / 7
  return (
    <figure style={{ margin: 0 }}>
      <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Estimated energy per day, from the meals that have a nutrition estimate">
        <defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#EADFCE" /><line x1="0" y1="0" x2="0" y2="6" stroke="#4E6B5B" strokeWidth="2" /></pattern></defs>
        {[0, .5, 1].map(f => <g key={f}><line x1={L} x2={W - 4} y1={y(max * f)} y2={y(max * f)} stroke="#E2DFD1" /><text x={L - 6} y={y(max * f) + 4} textAnchor="end">{Math.round(max * f)}</text></g>)}
        {plan.target && <g><rect x={L} width={W - L - 4} y={y(hi)} height={Math.max(y(lo) - y(hi), 2)} fill="#E58A1F" opacity=".22" /><text x={W - 6} y={y(hi) - 4} textAnchor="end">Your estimate</text></g>}
        {bars.map(b => {
          const x = L + b.i * bw + bw * .18, w = bw * .64
          const full = b.c === b.m && b.m > 0
          return (
            <g key={b.i}>
              {b.e != null && b.c > 0 && <rect x={x} y={y(b.e)} width={w} height={H - B - y(b.e)} rx="4" fill={full ? '#123D32' : 'url(#hatch)'} stroke={full ? 'none' : '#4E6B5B'} />}
              <text className="val" x={x + w / 2} y={(b.e != null && b.c > 0 ? y(b.e) : H - B) - 5} textAnchor="middle">{b.e != null && b.c > 0 ? Math.round(b.e) : '—'}</text>
              <text x={x + w / 2} y={H - 10} textAnchor="middle">D{b.i + 1}</text>
            </g>
          )
        })}
      </svg>
      <figcaption className="legend">
        <span><i style={{ background: '#123D32' }} />Every meal has an estimate</span>
        <span><i style={{ background: 'repeating-linear-gradient(45deg,#4E6B5B 0 2px,#EADFCE 2px 5px)' }} />Only some meals counted: the real day is higher</span>
        {plan.target && <span><i style={{ background: '#E58A1F', opacity: .4 }} />Your estimated energy range</span>}
      </figcaption>
      <details><summary className="fine">Chart data as a table</summary>
        <table className="fine"><thead><tr><th scope="col">Day</th><th scope="col">kcal counted</th><th scope="col">Meals counted</th></tr></thead>
          <tbody>{bars.map(b => <tr key={b.i}><td>{b.i + 1}</td><td>{b.e ?? 'not known'}</td><td>{b.c} of {b.m}</td></tr>)}</tbody></table>
      </details>
    </figure>
  )
}

const REASONS: Record<string, string> = { did_not_like: 'I did not like it', ingredients_unavailable: 'I did not have the ingredients', too_much_prep: 'It needed too much preparation' }

function Record({ day, meal, entry, onSaved, locked }: { day: number; meal: Meal; entry?: LogEntry; onSaved: (s: DietitianState['progress']) => void; locked: boolean }) {
  const [status, setStatus] = useState<LogStatus | ''>(entry?.status ?? '')
  const [fraction, setFraction] = useState(entry?.fraction ?? 0.5)
  const [reason, setReason] = useState(entry?.reason && entry.reason !== 'ate_something_else' ? entry.reason : '')
  const [servings, setServings] = useState(entry?.servings ?? meal.portion?.servings ?? 1)
  const [ate, setAte] = useState(entry?.ate ?? '')
  const [rating, setRating] = useState(entry?.rating ? String(entry.rating) : '')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')
  const save = async (next: LogStatus) => {
    setBusy(true); setMsg(''); setStatus(next)
    try { onSaved((await dietitianApi.log({ day_index: day, slot: meal.slot, status: next, servings, fraction: next === 'partial' ? fraction : undefined, reason: reason || undefined, ate, rating: rating || null })).progress); setMsg('Saved.') }
    catch (e) { setMsg((e as Error).message) }
    setBusy(false)
  }
  if (locked) return null
  return (
    <div className="record-row" aria-label={`Record ${SLOTS[meal.slot]}`}>
      <strong className="fine">Did you eat this?</strong>
      {meal.portion && <label className="fine">Servings eaten
        <select value={servings} onChange={e => setServings(Number(e.target.value))}>{STEPS.map(s => <option key={s} value={s}>{s}</option>)}</select></label>}
      <button type="button" className={status === 'eaten' ? 'chip on' : 'chip'} aria-pressed={status === 'eaten'} disabled={busy} onClick={() => void save('eaten')}>Ate it</button>
      {meal.portion && <button type="button" className={status === 'partial' ? 'chip on' : 'chip'} aria-pressed={status === 'partial'} disabled={busy} onClick={() => void save('partial')}>Ate part</button>}
      <button type="button" className={status === 'skipped' ? 'chip on' : 'chip'} aria-pressed={status === 'skipped'} disabled={busy} onClick={() => void save('skipped')}>Skipped</button>
      <button type="button" className={status === 'replaced' ? 'chip on' : 'chip'} aria-pressed={status === 'replaced'} disabled={busy} onClick={() => void save('replaced')}>Ate something else</button>
      {status === 'partial' && <label className="fine">How much<select value={fraction} onChange={e => setFraction(Number(e.target.value))}><option value={0.25}>A quarter</option><option value={0.5}>Half</option><option value={0.75}>Three quarters</option></select></label>}
      {(status === 'skipped' || status === 'replaced' || status === 'partial') && <label className="fine">Why (optional)<select value={reason} onChange={e => setReason(e.target.value)}><option value="">No reason</option>{Object.entries(REASONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>}
      {status === 'replaced' && <input type="text" maxLength={80} value={ate} onChange={e => setAte(e.target.value)} placeholder="What did you eat?" aria-label="What you ate instead" />}
      <label className="fine">Rating<select value={rating} onChange={e => setRating(e.target.value)}><option value="">None</option>{[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{n}</option>)}</select></label>
      {msg && <span role="status" className="fine">{msg}</span>}
    </div>
  )
}

function Remembered() {
  const [m, setM] = useState<MemoryView | null>(null)
  const [err, setErr] = useState('')
  useEffect(() => { dietitianApi.memory().then(setM).catch(() => setM(null)) }, [])
  const run = (f: () => Promise<MemoryView>) => { setErr(''); f().then(setM).catch(e => setErr((e as Error).message)) }
  if (!m || (m.confirmed.length === 0 && m.suggestions.length === 0)) return null
  return (
    <section className="card" aria-label="What I remember">
      <h2>What I remember</h2>
      <p className="fine">{m.note}</p>
      {m.suggestions.length > 0 && <ul>{m.suggestions.map(i => (
        <li key={i.id}>{i.text} <button type="button" className="btn primary small" onClick={() => run(() => dietitianApi.confirmMemory(i.id))}>Yes, remember</button>{' '}
          <button type="button" className="btn secondary small" onClick={() => run(() => dietitianApi.forgetMemory(i.id))}>No</button></li>))}</ul>}
      {m.confirmed.length > 0 && <ul>{m.confirmed.map(i => (
        <li key={i.id}>{i.kind === 'like_food' ? 'Prefer' : 'Leave out'}: <strong>{i.value}</strong>{' '}
          <button type="button" className="btn secondary small" onClick={() => run(() => dietitianApi.forgetMemory(i.id))}>Forget</button></li>))}</ul>}
      {err && <p className="tag warn" role="alert">{err}</p>}
    </section>
  )
}

function MealRow({ day, meal, editable, busy, act, plan, onProgress, entry, canRecord }: {
  day: number; meal: Meal; editable: boolean; busy: boolean; plan: DietWeek; entry?: LogEntry; canRecord: boolean
  act: (body: Record<string, unknown>) => Promise<boolean>; onProgress: (p: DietitianState['progress']) => void
}) {
  const r = meal.recipe
  const [opts, setOpts] = useState<{ card: Card; portion: Portion | null }[] | null>(null)
  const [why, setWhy] = useState('')
  const [open, setOpen] = useState(false)
  useEffect(() => { setOpts(null); setOpen(false) }, [r?.id, day])
  const p = meal.portion
  const loadOptions = async () => {
    setWhy('')
    try { setOpts((await dietitianApi.options(day, meal.slot)).options) } catch (e) { setWhy((e as Error).message) }
  }
  return (
    <li className="card meal-row" aria-labelledby={`m-${day}-${meal.slot}`}>
      {r ? <Photo recipe={r} /> : <div className="dish-photo placeholder" aria-hidden />}
      <div>
        <p className="eyebrow">{SLOTS[meal.slot]} · {meal.time}{meal.start_by && ` · start by ${meal.start_by}`}{meal.approved && <span className="status-chip" style={{ marginLeft: 8 }}><Check size={12} aria-hidden />Kept</span>}</p>
        <h3 id={`m-${day}-${meal.slot}`}>{r ? <a href={`#/dish/${r.id}`}>{r.title.replace(' (First-Party Keto Specification)', '')}</a> : `No ${SLOTS[meal.slot].toLowerCase()} suggestion`}</h3>
        {meal.note && <p className="tag warn" role="status">{meal.note}</p>}
        {r && <>
          <p className="meta">{[...r.cuisines, r.time_text || 'Cooking time not stated'].join(' · ')}</p>
          {p ? (
            <p className="tag">{p.servings} {p.servings === 1 ? 'serving' : 'servings'}{p.grams ? ` (about ${p.grams} g)` : ''} · {kcal(p.energy)} · protein {g(p.protein)} · carbohydrate {g(p.carbohydrate)} · fat {g(p.fat)} (estimates)</p>
          ) : (
            r.at_least ? <p className="tag warn">Nutrition not complete: at least {kcal(r.at_least.energy)} and {g(r.at_least.protein)} protein per serving, without the {r.at_least.left_out.join(', ').toLowerCase()} (amount not stated). Not counted toward your target.</p>
            : <p className="tag warn">{r.per_serving ? `Nutrition is only known for the whole recipe (${kcal(r.per_serving.energy)}), so no serving size can be set.` : 'Nutrition unknown: it cannot be worked out from this recipe’s ingredient list, so it is not counted toward your target.'}</p>
          )}
          {meal.explanation && meal.explanation.length > 0 && <ul className="fine why-list" aria-label="Why this meal">{meal.explanation.map(x => <li key={x}>{x}</li>)}</ul>}
          {r.original_spec && <p className="fine">Original NutriVanta specification, not cooked and tasted in a kitchen. Its nutrition is calculated from the listed grams.</p>}
          {p && p.not_known.length > 0 && <p className="fine">Not counted in these figures: {p.not_known.join(', ')}.</p>}
          {meal.missing.length > 0 && <p className="fine">Not available for this recipe: {meal.missing.join(', ')}.</p>}
          <details open={open} onToggle={e => setOpen((e.target as HTMLDetailsElement).open)}>
            <summary>{p ? 'Ingredients for your portion' : 'Ingredients (whole recipe)'}</summary>
            {p ? (
              <ul className="ing-list">{p.ingredients.map((x, i) => (
                <li key={i}>{x.text}{x.grams != null && <span className="g"> · about {x.grams} g</span>}
                  {x.kind === 'whole' && <span className="g"> · amount as written for the whole recipe, not rescaled</span>}
                  {x.kind === 'unmeasured' && <span className="g"> · no amount stated</span>}</li>))}</ul>
            ) : <p className="fine">Open the recipe for the full ingredient list. Amounts there are for the whole recipe{r.per_serving ? '' : ''}.</p>}
            <p className="fine">{p ? `Amounts are your ${p.servings}-serving share of a recipe that makes ${p.recipe_servings}. The method is written for the whole recipe.` : ''}</p>
          </details>
          <div className="meal-tools">
            <a className="btn secondary small" href={`#/dish/${r.id}`}>View recipe</a>
            {editable && <button type="button" className="btn secondary small" disabled={busy}
              onClick={() => void dietitianApi.focus(day, meal.slot).then(() => { window.dispatchEvent(new Event('nv-open-assistant')) }).catch(e => setWhy((e as Error).message))}>Ask the Dietitian why</button>}
            {editable && <>
              <label>Portion<select value={p?.servings ?? ''} disabled={busy || !p && !r.per_serving} aria-label={`Servings for ${SLOTS[meal.slot]}`}
                onChange={e => void act({ action: 'portion', day_index: day, slot: meal.slot, servings: Number(e.target.value) })}>
                {!p && <option value="">Not sizable</option>}{STEPS.map(s => <option key={s} value={s}>{s} {s === 1 ? 'serving' : 'servings'}</option>)}</select></label>
              <button type="button" className="btn secondary small" disabled={busy} onClick={() => void loadOptions()}><Replace size={14} aria-hidden />Replace</button>
              <button type="button" className="btn secondary small" disabled={busy || meal.approved} onClick={() => void act({ action: 'approve_meal', day_index: day, slot: meal.slot })}>Keep this meal</button>
            </>}
          </div>
          {why && <p className="tag warn" role="alert">{why}</p>}
          {opts && (
            <div className="options-panel">
              <strong>Dishes that fit your saved choices</strong>
              {opts.length === 0 ? <p className="fine">No other dish in the library fits your choices for this meal.</p> : (
                <ul>{opts.map(o => (
                  <li key={o.card.id}>
                    {o.card.photo ? <img className="thumb" src={o.card.photo.url} alt="" loading="lazy" /> : <span className="thumb" aria-hidden />}
                    <span className="grow"><strong>{o.card.title}</strong><br /><span className="fine">{o.portion ? `${o.portion.servings} serving · ${kcal(o.portion.energy)}` : 'No nutrition estimate'}</span></span>
                    <button type="button" className="btn primary small" disabled={busy} onClick={() => void act({ action: 'replace', day_index: day, slot: meal.slot, recipe_id: o.card.id }).then(ok => ok && setOpts(null))}>Use this</button>
                  </li>))}</ul>)}
              <button type="button" className="btn secondary small" onClick={() => setOpts(null)}>Close</button>
            </div>
          )}
        </>}
        {r && canRecord && <Record key={`${day}-${meal.slot}-${r.id}`} day={day} meal={meal} entry={entry} onSaved={onProgress} locked={false} />}
      </div>
    </li>
  )
}

export default function MyDietPlan() {
  const [state, setState] = useState<DietitianState | null>(null)
  const [view, setView] = useState<'draft' | 'approved'>('draft')
  const [day, setDay] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [loadError, setLoadError] = useState('')
  const started = useRef(false)

  const load = async () => {
    try {
      const next = await dietitianApi.state()
      setState(next); setLoadError('')
      if (!started.current) { started.current = true; setView(next.plan_draft && (!next.plan_approved || signature(next.plan_draft) !== signature(next.plan_approved)) ? 'draft' : 'approved'); setDay(next.today_index ?? 0) }
    } catch (e) { setLoadError((e as Error).message) }
  }
  useEffect(() => { void load() }, [])

  if (!state) return loadError ? <Failure message={loadError} retry={() => void load()} /> : <Skeleton label="Loading your plan" cards={2} />
  const plan = view === 'approved' ? state.plan_approved : state.plan_draft
  if (!state.plan_draft && !state.plan_approved) return (
    <section className="page-shell">
      <header className="page-head"><p className="eyebrow">Your week</p><h1>My Diet Plan</h1></header>
      <div className="empty">
        <h2>No plan yet</h2>
        <p>{state.profile_summary.has_profile ? 'Your profile is saved. The AI Dietitian will review your assessment and draft a 7-day plan from it.' : 'Your plan is built from your profile. Set it up first, then the AI Dietitian drafts your week.'}</p>
        <a className="btn primary" href={state.profile_summary.has_profile ? '#/' : '#/profile'}>{state.profile_summary.has_profile ? 'Go to AI Dietitian' : 'Set up My Profile'}</a>
      </div>
    </section>
  )
  const shown = plan ?? state.plan_draft ?? state.plan_approved!
  const d = shown.days[Math.min(day, shown.days.length - 1)]
  const idx = Math.min(day, shown.days.length - 1)
  const editable = view === 'draft'
  const differs = Boolean(state.plan_approved && state.plan_draft && signature(state.plan_approved) !== signature(state.plan_draft))

  const act = async (body: Record<string, unknown>) => {
    if (busy) return false
    setBusy(true); setError('')
    try {
      const r = await dietitianApi.adjust(body)
      setState(s => s && { ...s, plan_draft: r.plan_draft, plan_approved: r.plan_approved })
      return true
    } catch (e) { setError((e as Error).message); return false } finally { setBusy(false) }
  }
  const regenerate = async () => {
    setBusy(true); setError('')
    try { await dietitianApi.generatePlan(); await load(); setView('draft') } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  const progressDay = state.progress.days[idx]
  const totals = d.day_totals
  const verdict = totals && compare(totals)
  const s = shown.summary

  const notes = [...(shown.notices ?? []), ...(!shown.target ? ['There is no calorie estimate for your profile, so portions are not sized and days are not added up.'] : [])]
  return (
    <section className="page-shell plan-page">
      <header className="plan-head">
        <div>
          <p className="eyebrow">Your week</p>
          <h1>My Diet Plan</h1>
          <p className="lede">Replace a dish or change a portion and only that meal changes; the day is added up again.</p>
        </div>
        <div className="plan-controls">
          <div className="segmented" role="group" aria-label="Which plan">
            <button type="button" className={view === 'draft' ? 'on' : ''} aria-pressed={view === 'draft'} disabled={!state.plan_draft} onClick={() => setView('draft')}>Draft (editing)</button>
            <button type="button" className={view === 'approved' ? 'on' : ''} aria-pressed={view === 'approved'} disabled={!state.plan_approved} onClick={() => setView('approved')}>Approved (what you follow)</button>
          </div>
          <span className={`status-chip ${shown.status === 'draft' ? 'draft' : ''}`}>{shown.status === 'approved' ? `Approved ${shown.approved_at?.slice(0, 10) ?? ''}` : 'Draft: not approved yet'}</span>
        </div>
      </header>
      {error && <Failure message={error} />}
      {editable && (
        <div className="plan-actions">
          <button type="button" className="btn primary" disabled={busy} onClick={() => void act({ action: 'approve_plan' }).then(ok => ok && setView('approved'))}><Check size={16} aria-hidden />{state.plan_approved ? 'Approve this version' : 'Approve plan'}</button>
          {differs && <button type="button" className="btn secondary" disabled={busy} onClick={() => void act({ action: 'restore_approved' })}>Restore the approved plan</button>}
          <button type="button" className="btn secondary" disabled={busy} onClick={() => void regenerate()}><RefreshCw size={16} aria-hidden />Draft a new week</button>
          {state.plan_approved && <span className="fine">Your approved plan is unchanged until you approve this draft.</span>}
        </div>
      )}
      {notes.length > 0 && (
        <details className="plan-notes"><summary>{notes.length} note{notes.length > 1 ? 's' : ''} about this plan</summary>
          {notes.map(n => <p key={n} className="fine">{n}</p>)}{!shown.target && <p className="fine"><a href="#/dietitian">Review the assessment</a></p>}</details>
      )}

      <div className="plan-layout">
        <div className="plan-main">
          <section aria-label="Week at a glance">
            <h2 className="mini-title">Week at a glance</h2>
            <div className="day-pills" role="group" aria-label="Days">
              {shown.days.map((x, i) => {
                const t = x.day_totals
                const full = !!t && t.counted === t.meals && t.meals > 0
                return (
                  <button key={i} type="button" className="day-tile" aria-pressed={i === idx} onClick={() => setDay(i)}>
                    {i === idx && <motion.i className="day-pill-bg" layoutId="day-pill" transition={{ type: 'spring', stiffness: 420, damping: 38 }} />}
                    <b>Day {i + 1}</b>
                    <span>{dateOf(shown, i) || (state.today_index === i && view === 'approved' ? 'Today' : `${t ? t.counted : 0}/${t ? t.meals : x.meals.length} counted`)}</span>
                    <i className={`dot ${full ? 'ok' : 'part'}`} aria-hidden />
                  </button>
                )
              })}
            </div>
          </section>

      <section aria-label={`Day ${idx + 1}`}>
        <div className="section-head"><h2>Day {idx + 1}{dateOf(shown, idx) ? ` · ${dateOf(shown, idx)}` : ''}</h2></div>
        {totals && (
          <div className="card" style={{ marginBottom: 'var(--s3)' }}>
            <div className="stat-row">
              <div><strong>{kcal(totals.energy)}</strong><span>energy, {totals.counted} of {totals.meals} meals counted</span></div>
              <div><strong>{g(totals.protein)}</strong><span>protein</span></div>
              <div><strong>{g(totals.carbohydrate)}</strong><span>carbohydrate</span></div>
              <div><strong>{g(totals.fat)}</strong><span>fat</span></div>
            </div>
            {verdict && <p className={`tag ${verdict.tone}`} style={{ marginTop: 'var(--s3)' }}>{verdict.text}</p>}
            {totals.counted < totals.meals && <p className="fine">Meals without an estimate are not in these totals, and nothing else you eat is either.</p>}
          </div>
        )}
        <ol className="plan-list" style={{ display: 'grid', gap: 'var(--s3)', listStyle: 'none', padding: 0 }}>
          {d.meals.map(m => (
            <MealRow key={`${idx}-${m.slot}`} day={idx} meal={m} editable={editable} busy={busy} act={act} plan={shown}
              canRecord={view === 'approved' && state.today_index !== null && idx <= state.today_index}
              entry={progressDay?.entries.find(e => e.slot === m.slot)}
              onProgress={p => setState(s => s && { ...s, progress: p })} />
          ))}
        </ol>
        </section>
        </div>
        <aside className="plan-side">
          <Remembered />
          <section className="card plan-summary" aria-label="Weekly summary">
            <h2>Weekly summary</h2>
            {shown.target ? <WeekChart plan={shown} /> : <p>No chart: there is no energy estimate to compare with.</p>}
            <div className="stat-row" style={{ marginTop: 'var(--s3)' }}>
              <div><strong>{s.meals_planned} of {s.meals_total}</strong><span>meal slots filled</span></div>
              <div><strong>{s.meals_counted} of {s.meals_planned}</strong><span>meals with a nutrition estimate</span></div>
              <div><strong>{s.distinct}</strong><span>different dishes</span></div>
              {s.average && <div><strong>{s.average.energy != null ? Math.round(s.average.energy).toLocaleString('en-IN') : '—'} kcal</strong><span>average of the {s.days_complete} fully counted days</span></div>}
            </div>
            {s.nutrition && <p className="tag" role="status">Nutrition completeness: {s.nutrition.complete} of {s.meals_planned} meals calculable, {s.nutrition.lower_bound} partial (lower bound), {s.nutrition.unknown} unknown. {s.nutrition.target_validated ? 'Every meal is calculable, so the week is checked against your estimate.' : 'The week is not validated against your target, because some meals have no calculable nutrition.'}</p>}
            {s.limits && s.limits.length > 0 && <p className="fine">{s.limits.join(' ')}</p>}
            {s.days_complete === 0 && <p className="fine">No day has an estimate for every meal, so no weekly average or protein total is shown. Nothing has been filled in.</p>}
            {s.statuses && <p className="fine">Against your estimate: {s.statuses.close} close, {s.statuses.below} below, {s.statuses.above} above, {s.statuses.unknown} not comparable.</p>}
            {s.repeats.length > 0 && <p className="fine">Repeated because few dishes fit your choices: {s.repeats.join(', ')}.</p>}
            {s.meals_planned < s.meals_total && <p className="fine">{s.meals_total - s.meals_planned} meal slots have no dish: nothing in the library fits all your choices there. Changing a restriction on your profile may help.</p>}
          </section>
        </aside>
      </div>
    </section>
  )
}
