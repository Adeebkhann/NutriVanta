import { ArrowUpRight, ExternalLink, Info, Leaf, SearchX, Send, ShieldAlert } from 'lucide-react'
import { motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { api, type AskResult, type Calculation, type Citation } from '../api'
import { Failure } from '../ui'

const EXAMPLES = [
  { group: 'Food data', items: ['Which five fruits contain iron?', 'Compare protein in paneer, tofu and lentils', 'How much calcium is in 100 g of spinach?'] },
  { group: 'Knowledge', items: ['What is dietary fibre?', 'What is the difference between types of rice?', 'Which foods can replace paneer?'] },
]

// Kept in memory while the tab is open, so leaving for a recipe and returning does not lose the answer.
let memory: { asked: string; result: AskResult | null } = { asked: '', result: null }
let pending = ''
export function askFromElsewhere(question: string) {
  pending = question
  location.hash = '#/ask'
}

function CalculationCard({ c }: { c: Calculation }) {
  const rows = c.rows
  const comparable = rows.length > 1 && !rows.some(r => String(r[0]).toLowerCase().startsWith('total'))
  const datasetCol = c.columns.findIndex(h => h.toLowerCase() === 'dataset')
  const columns = c.columns.filter((_, j) => j !== datasetCol)
  const visibleRows = rows.map(r => r.filter((_, j) => j !== datasetCol))
  const notes = c.notes.filter(n => !/datasets,\s*per 100 g unless stated/i.test(n))
  const top = columns.map((_, j) => {
    const values = visibleRows.map(r => r[j])
    return comparable && j > 0 && values.every(v => typeof v === 'number' && v >= 0) ? Math.max(...values as number[]) : 0
  })
  return (
    <div className="card calc">
      <p className="eyebrow"><Leaf size={16} aria-hidden />Calculated from food-composition data</p>
      <h2>{c.title}</h2>
      <p>{c.summary}</p>
      <div className="table-wrap" tabIndex={0} role="region" aria-label={c.title}>
        <table>
          <thead><tr>{columns.map((h, i) => <th key={i} scope="col">{h}</th>)}</tr></thead>
          <tbody>
            {visibleRows.map((r, i) => (
              <tr key={i}>
                {r.map((v, j) => j === 0 && typeof v === 'string' ? <th key={j} scope="row">{v}</th> : (
                  <td key={j}>
                    {v}
                    {top[j] > 0 && <span className="meter" aria-hidden><i style={{ width: `${(Number(v) / top[j]) * 100}%` }} /></span>}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {notes.length > 0 && <ul className="fine notes">{notes.map((n, i) => <li key={i}>{n}</li>)}</ul>}
      {c.sources.length > 0 && (
        <details>
          <summary>Data sources and licences ({c.sources.length})</summary>
          <ul className="fine">
            {c.sources.map(s => (
              <li key={s.food_id}>{s.name} — {s.dataset}, record {s.dataset_record}. <a href={s.licence_url} target="_blank" rel="noreferrer">{s.licence}</a>. {s.attribution}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}

function locator(c: Citation) {
  return [c.section_heading, c.paragraph_reference, c.page_number !== null ? `PDF page ${c.page_number}` : null]
    .filter(Boolean).join(' · ')
}

function SourceCard({ n, c, showQuote = true }: { n: number; c: Citation; showQuote?: boolean }) {
  const s = c.source
  return (
    <li className="card source" id={`source-${n}`} tabIndex={-1}>
      <span className="source-n" aria-hidden>{n}</span>
      <div>
        <h3>{s.title}</h3>
        <p className="meta">
          {[s.publisher, s.publication_date ?? 'date not stated', s.jurisdiction ?? 'country not stated'].filter(Boolean).join(' · ')}
        </p>
        {locator(c) && <p className="meta">{locator(c)}</p>}
        {showQuote && <blockquote>{c.quote}</blockquote>}
        <details>
          <summary>Full passage and licence</summary>
          <p className="passage">{c.original_text}</p>
          <dl className="facts">
            <dt>Author</dt><dd>{s.author ?? 'not stated'}</dd>
            <dt>Edition</dt><dd>{s.edition_or_version ?? 'not stated'}</dd>
            <dt>Licence</dt><dd><a href={s.licence_url} target="_blank" rel="noreferrer">{s.licence_name}</a></dd>
            <dt>Attribution</dt><dd>{s.attribution_requirements ?? 'none recorded'}</dd>
            <dt>Retrieved</dt><dd>{s.retrieval_date ?? 'not recorded'}</dd>
            <dt>Passage ID</dt><dd>{c.chunk_id}</dd>
          </dl>
        </details>
        <a className="link" href={s.source_url} target="_blank" rel="noreferrer">
          Open original<ExternalLink size={14} aria-hidden />
        </a>
      </div>
    </li>
  )
}

export default function Ask({ compact = false }: { compact?: boolean }) {
  const [question, setQuestion] = useState(memory.asked)
  const [asked, setAsked] = useState(memory.asked)
  const [result, setResult] = useState<AskResult | null>(memory.result)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const running = useRef<AbortController | null>(null)
  const sessionId = useRef<string>(typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : `s-${Date.now()}`)

  async function send(text: string) {
    const q = text.trim()
    if (q.length < 3) return
    running.current?.abort()
    const controller = new AbortController()
    running.current = controller
    setAsked(q); setResult(null); setError(''); setBusy(true)
    try {
      const answer = await api.ask(q, controller.signal, sessionId.current)
      memory = { asked: q, result: answer }
      setResult(answer)
    } catch (e) {
      if ((e as Error).name !== 'AbortError') setError((e as Error).message)
    } finally {
      if (running.current === controller) setBusy(false)
    }
  }

  // A question typed on the home page is sent as soon as this page opens.
  useEffect(() => {
    if (!pending) return
    const q = pending
    pending = ''
    setQuestion(q)
    void send(q)
  }, [])

  function jump(n: number) {
    const el = document.getElementById(`source-${n}`)
    el?.scrollIntoView({ block: 'center' })
    el?.focus({ preventScroll: true })
  }

  return (
    <>
      <header className="page-head">
        <p className="eyebrow">Nutrition assistant</p>
        <h1>Ask NutriVanta</h1>
        <p className="lede">Numbers come from USDA and UK food-composition tables; explanations come from a small library of sources. Answers can be wrong; check the source.</p>
      </header>
      <div className="ask-layout">
      <div>
      <form onSubmit={e => { e.preventDefault(); void send(question) }} className="ask-form">
        <label htmlFor="q">Your question</label>
        <div className="composer">
          <input id="q" value={question} maxLength={300} autoComplete="off" placeholder="What is dietary fibre?"
            onChange={e => setQuestion(e.target.value)} />
          <button className="btn primary" type="submit" disabled={busy || question.trim().length < 3}>
            <Send size={18} aria-hidden />Ask
          </button>
        </div>
      </form>
      <p className="privacy"><ShieldAlert size={16} aria-hidden />Don't type medical or personal health details. Questions aren't saved.</p>

      <div aria-live="polite">
        {busy && (
          <div className="card thinking" role="status">
            <div><span className="dots" aria-hidden><i /><i /><i /></span><p>Searching the library and writing an answer. The first one can take a minute.</p></div>
            <span className="skeleton" aria-hidden /><span className="skeleton" aria-hidden /><span className="skeleton" aria-hidden />
          </div>
        )}
        {error && <Failure message={error} retry={() => void send(asked)} />}

        {result && (
          <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} aria-label="Result">
            <p className="asked">{asked}</p>

            {result.status === 'answered' && (
              <>
                {(result.calculations ?? []).map((c, i) => <CalculationCard key={i} c={c} />)}
                {result.statements.length > 0 && (
                  <div className="card answer">
                    <p className="eyebrow"><Leaf size={16} aria-hidden />AI answer from the library</p>
                    {result.statements.map((s, i) => (
                      <p key={i}>{s.text}<button className="cite" onClick={() => jump(i + 1)} aria-label={`Source ${i + 1}`}>{i + 1}</button></p>
                    ))}
                    <p className="fine">
                      Code checked that each quote below exists in the named source and a second check compared each sentence with its quote.
                      Neither proves the quote supports the sentence, so read it. Guidance from other countries may not apply in India.
                      {result.rejected_statements > 0 && ` ${result.rejected_statements} sentence(s) were removed because their citation failed a check.`}
                    </p>
                  </div>
                )}
                {(result.unanswered ?? []).map((u, i) => (
                  <div key={i} className="panel panel-neutral">
                    <SearchX size={22} aria-hidden />
                    <div><h2>Part not answered</h2><p><strong>{u.question}</strong></p><p>{u.message}</p></div>
                  </div>
                ))}
                {result.statements.length > 0 && (
                  <>
                    <h2>Sources</h2>
                    <ol className="sources">{result.statements.map((s, i) => <SourceCard key={i} n={i + 1} c={s.citation} />)}</ol>
                  </>
                )}
              </>
            )}

            {result.status === 'refused' && (
              <div className="panel panel-refer">
                <ShieldAlert size={22} aria-hidden />
                <div><h2>Outside what NutriVanta answers</h2><p>{result.message}</p></div>
              </div>
            )}
            {result.status === 'insufficient' && (
              <div className="panel panel-neutral">
                <SearchX size={22} aria-hidden />
                <div><h2>{result.reason_code === 'clarify' ? 'A quick question first' : result.reason_code === 'no_data' ? 'No data for that' : 'Not enough evidence'}</h2><p>{result.message}</p></div>
              </div>
            )}
            {(result.status === 'model_unavailable' || result.status === 'model_error') && (
              <>
                <div className="panel panel-caution">
                  <Info size={22} aria-hidden />
                  <div><h2>No AI answer</h2><p>{result.message}</p></div>
                </div>
                <h2>Matching passages</h2>
                <ol className="sources">{result.passages.map((c, i) => <SourceCard key={c.chunk_id} n={i + 1} c={c} showQuote={false} />)}</ol>
              </>
            )}
          </motion.section>
        )}
      </div>
      </div>

      {!compact && (
        <aside className="card suggest" aria-label="Example questions">
          {EXAMPLES.map(g => (
            <div key={g.group}>
              <h2>{g.group}</h2>
              {g.items.map(e => (
                <button key={e} disabled={busy} onClick={() => { setQuestion(e); void send(e) }}>{e}<ArrowUpRight size={16} aria-hidden /></button>
              ))}
            </div>
          ))}
        </aside>
      )}
      </div>
    </>
  )
}
