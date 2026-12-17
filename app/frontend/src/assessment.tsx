import type { Assessment } from './api'

const range = (v: number[]) => v[0] === v[1] ? `${v[0].toLocaleString('en-IN')}` : `${v[0].toLocaleString('en-IN')} to ${v[1].toLocaleString('en-IN')}`

export function EnergyEstimate({ a }: { a: Assessment }) {
  return (
    <>
      <section className="card" aria-label="Your energy estimate">
        <h2>{a.status === 'clinician' ? 'Your clinician’s energy target' : 'Your energy estimate'}</h2>
        {a.target && <p className="tag">{a.status === 'estimate' ? 'About ' : ''}{range(a.target)} kcal a day{a.status === 'estimate' ? ' (estimate)' : ''}</p>}
        {a.daily && a.resting && <p className="meta">Estimated use: {range(a.resting)} kcal at rest, {range(a.daily)} kcal with your activity.
          {a.protein_g !== null && ` Protein for a healthy adult: about ${a.protein_g} g a day.`}</p>}
        {a.status === 'needs_input' && <p>No estimate yet. <a href="#/profile">Add to your profile</a>: {a.missing.join(', ')}.</p>}
        {a.reasons.map(r => <p key={r} className="fine">{r}</p>)}
        {a.status !== 'needs_input' && a.status !== 'withheld' && (
          <details>
            <summary>How this is worked out</summary>
            <p className="fine">{a.method}. {a.status === 'estimate' && 'Losing weight takes off at most 500 kcal or 20% from BMI 23+, not below NutriVanta’s caution limit of 1,200 (female) or 1,500 (male) kcal (not a validated medical minimum); gaining adds at most 300 kcal or 10%. Protein uses 0.83 g per kg (ICMR-NIN 2020).'}</p>
            <ul className="fine">{a.limitations.map(x => <li key={x}>{x}</li>)}</ul>
          </details>
        )}
      </section>
      {a.guidance && (
        <section className="card" aria-label={a.guidance.title}>
          <h2>{a.guidance.title}</h2>
          <p className="meta">{a.guidance.summary}</p>
          <details>
          <summary>What to include, limit and swap, with portions</summary>
          <dl className="facts">{a.guidance.rows.map(([topic, text]) => <div key={topic}><dt>{topic}</dt><dd>{text}</dd></div>)}</dl>
          </details>
          {a.guidance.notes.map(n => <p key={n} className="fine" style={{ overflowWrap: 'anywhere' }}>{n}</p>)}
        </section>
      )}
    </>
  )
}
