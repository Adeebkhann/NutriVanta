import { useEffect, useState } from 'react'
import { dietitianApi, type DietitianState } from '../api'
import { Failure, Skeleton } from '../ui'

const SLOT = { breakfast: 'Breakfast', lunch: 'Lunch', snack: 'Evening snack', dinner: 'Dinner' }
const STATUS: Record<string, string> = { eaten: 'Ate it', partial: 'Ate part', skipped: 'Skipped', replaced: 'Ate something else' }
const kcal = (n: number | null) => n == null ? 'not known' : `${Math.round(n).toLocaleString('en-IN')} kcal`

export default function Progress() {
  const [state, setState] = useState<DietitianState | null>(null)
  const [error, setError] = useState('')
  const [kg, setKg] = useState('')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')
  const load = () => { setError(''); dietitianApi.state().then(setState).catch(e => setError((e as Error).message)) }
  useEffect(load, [])
  if (error) return <Failure message={error} retry={load} />
  if (!state) return <Skeleton label="Loading your progress" cards={2} />
  const p = state.progress
  const saveWeight = async () => {
    const v = Number(kg)
    if (!(v >= 20 && v <= 400)) { setMsg('Enter a weight between 20 and 400 kg.'); return }
    setBusy(true); setMsg('')
    try { const r = await dietitianApi.weight(v); setState(s => s && { ...s, progress: r.progress }); setKg(''); setMsg('Saved.') }
    catch (e) { setMsg((e as Error).message) }
    setBusy(false)
  }
  return (
    <section className="page-shell">
      <header className="page-head">
        <p className="eyebrow">Planned against what you did</p>
        <h1>My Progress</h1>
        <p className="lede">Only what you record appears here. Nothing is estimated or filled in for you.</p>
      </header>

      {!p.has_plan ? (
        <div className="empty">
          <h2>No approved plan to follow yet</h2>
          <p>Progress starts when you approve a plan in My Diet Plan and record your meals.</p>
          <a className="btn primary" href="#/plan">Open My Diet Plan</a>
        </div>
      ) : (
        <>
          <section className="card" aria-label="Summary">
            <h2>Meals so far</h2>
            {p.recorded === 0 ? <p>You have not recorded any meal yet, so there is no adherence figure. Record a meal from today's card in <a href="#/plan">My Diet Plan</a>.</p> : (
              <div className="stat-row">
                <div><strong>{p.counts.eaten}</strong><span>ate it</span></div>
                <div><strong>{p.counts.skipped}</strong><span>skipped</span></div>
                <div><strong>{p.counts.replaced}</strong><span>ate something else</span></div>
                {p.adherence && <div><strong>{p.adherence.eaten} of {p.adherence.of}</strong><span>recorded meals eaten as planned</span></div>}
                {p.ratings && <div><strong>{p.ratings.average.toFixed(1)} / 5</strong><span>average rating, {p.ratings.n} rated</span></div>}
              </div>
            )}
          </section>

          <section className="card" aria-label="Day by day">
            <h2>Planned and recorded, day by day</h2>
            <table>
              <thead><tr><th scope="col">Day</th><th scope="col">Planned</th><th scope="col">Recorded meals</th><th scope="col">Energy of meals eaten</th></tr></thead>
              <tbody>{p.days.map(d => (
                <tr key={d.day_index}>
                  <td>Day {d.day_index + 1}{p.today_index === d.day_index ? ' (today)' : ''}</td>
                  <td>{d.planned_energy != null ? `${kcal(d.planned_energy)} (${d.planned_counted} of ${d.meals} meals counted)` : 'not known'}</td>
                  <td>{d.recorded} of {d.meals}</td>
                  <td>{d.recorded === 0 ? 'Nothing recorded' : d.eaten_energy != null && d.eaten_counted > 0 ? `${kcal(d.eaten_energy)} (${d.eaten_counted} meals with an estimate)` : 'not known'}</td>
                </tr>))}
              </tbody>
            </table>
            {p.days.some(d => d.entries.length > 0) && (
              <ul className="log-list">
                {p.days.flatMap(d => d.entries.map(e => (
                  <li key={`${d.day_index}-${e.slot}`}><strong>Day {d.day_index + 1} · {SLOT[e.slot]}:</strong> {STATUS[e.status]}{e.title && e.status !== 'replaced' ? ` · ${e.title}` : ''}{e.ate ? ` · ${e.ate}` : ''}{e.rating ? ` · rated ${e.rating}/5` : ''}</li>)))}
              </ul>
            )}
          </section>
        </>
      )}

      <section className="card" aria-label="Weight">
        <h2>Weight</h2>
        {p.weights.length === 0 ? <p>No weight recorded.</p> : (
          <ul className="log-list">{p.weights.map(w => <li key={w.on}>{w.on}: {w.kg} kg</li>)}</ul>
        )}
        {p.weight_change != null ? <p>Change since your first entry: {p.weight_change > 0 ? '+' : ''}{p.weight_change.toFixed(1)} kg.</p> : p.weights.length === 1 ? <p className="fine">A change appears after a second entry.</p> : null}
        <div className="btn-row">
          <label>Today's weight (kg)<input type="number" inputMode="decimal" min={20} max={400} step="0.1" value={kg} onChange={e => setKg(e.target.value)} /></label>
          <button type="button" className="btn secondary" disabled={busy || !kg} onClick={() => void saveWeight()}>Save weight</button>
        </div>
        {msg && <p role="status" className="fine">{msg}</p>}
      </section>
    </section>
  )
}
