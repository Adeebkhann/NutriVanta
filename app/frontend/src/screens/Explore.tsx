import { ArrowLeftRight, Check, CircleHelp, Plus, X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { api, type Dish, type Explore as Result } from '../api'
import { Initial } from '../art'
import { Failure, Skeleton, useLoad } from '../ui'

type Props = {
  excluded: string[]; setExcluded: (ids: string[]) => void
  featured: string | null; setFeatured: (id: string | null) => void
}

const DIET = (d: Dish) => d.dietary_tags.includes('vegetarian')
  ? d.dietary_tags.includes('vegan') ? 'Vegan by listed ingredients' : 'Vegetarian by listed ingredients'
  : 'Diet status not confirmed'

export default function Explore({ excluded, setExcluded, featured, setFeatured }: Props) {
  const ingredients = useLoad(api.ingredients, 'ingredients')
  const [result, setResult] = useState<Result | null>(null)
  const [error, setError] = useState('')
  const [note, setNote] = useState('')
  const [swapping, setSwapping] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const heading = useRef<HTMLHeadingElement>(null)
  const key = excluded.join(',')

  useEffect(() => {
    let live = true
    setResult(null); setError(''); setNote('')
    api.explore(excluded).then(r => {
      if (!live) return
      setResult(r)
      // A dish that no longer passes must never stay selected.
      if (!r.eligible.some(d => d.recipe_id === featured)) setFeatured(r.eligible[0]?.recipe_id ?? null)
    }, e => live && setError((e as Error).message))
    return () => { live = false }
  }, [key, attempt])

  async function swap() {
    if (!featured) return
    setSwapping(true); setNote(''); setError('')
    try {
      const r = await api.swap(excluded, featured)
      setResult(r)
      setFeatured(r.selected?.recipe_id ?? (r.eligible.some(d => d.recipe_id === featured) ? featured : null))
      setNote(r.message ?? `Now showing ${r.selected?.name}. All filters were checked again.`)
      heading.current?.focus()
    } catch (e) {
      setResult(null); setError((e as Error).message)
    } finally {
      setSwapping(false)
    }
  }

  const toggle = (id: string) => setExcluded(excluded.includes(id) ? excluded.filter(x => x !== id) : [...excluded, id])
  const selected = result?.eligible.find(d => d.recipe_id === featured) ?? null

  return (
    <>
      <a className="link" href="#/explore">Back to recipes</a>
      <h1>Prototype dishes</h1>
      <p className="lede">Three prototype recipes. This is not a meal plan or a full day's diet.</p>
      <div className="panel panel-caution">
        <CircleHelp size={22} aria-hidden />
        <p><strong>Allergen status is not confirmed for any of these dishes.</strong> Leaving out an ingredient is a
          preference filter, not an allergy check. Unlisted sub-ingredients and traces are unknown.</p>
      </div>

      <section className="card filters" aria-labelledby="leave-out">
        <div className="row">
          <h2 id="leave-out">Leave out ingredients</h2>
          {excluded.length > 0 && <button className="link" onClick={() => setExcluded([])}>Clear all</button>}
        </div>
        {ingredients.error && <Failure message={ingredients.error} retry={ingredients.retry} />}
        <div className="chips">
          {ingredients.data?.map(i => {
            const on = excluded.includes(i.food_id)
            return (
              <button key={i.food_id} className={on ? 'chip on' : 'chip'} aria-pressed={on} onClick={() => toggle(i.food_id)}>
                {on ? <Check size={16} aria-hidden /> : <Plus size={16} aria-hidden />}{i.name}
              </button>
            )
          })}
        </div>
      </section>

      {error && <Failure message={error} retry={() => setAttempt(a => a + 1)} />}
      {!result && !error && <Skeleton label="Checking your exclusions" />}

      {result && (
        <>
          <section aria-labelledby="selected">
            <h2 id="selected" ref={heading} tabIndex={-1}>Selected dish</h2>
            <p role="status" className="fine">{note}</p>
            <AnimatePresence mode="wait">
              {selected ? (
                <motion.article key={selected.recipe_id} className="card spotlight" initial={{ opacity: 0, x: 24 }}
                  animate={{ opacity: swapping ? 0.5 : 1, x: 0 }} exit={{ opacity: 0, x: -24 }} transition={{ duration: 0.28 }}>
                  <Initial name={selected.name} />
                  <div>
                    <h3>{selected.name}</h3>
                    <p>{DIET(selected)}</p>
                    <p className="tag warn">{selected.allergen_note}</p>
                    <p className="fine">{selected.verification}</p>
                    <div className="actions">
                      <a className="btn primary" href={`#/recipe/${selected.recipe_id}`}>View recipe</a>
                      <button className="btn secondary" onClick={() => void swap()} disabled={swapping}>
                        <ArrowLeftRight size={18} aria-hidden />{swapping ? 'Checking…' : 'Swap dish'}
                      </button>
                    </div>
                  </div>
                </motion.article>
              ) : (
                <div className="panel panel-neutral">
                  <X size={22} aria-hidden />
                  <div><h3>No dish can be selected</h3><p>Every dish lists something you left out. Remove an exclusion to see dishes again.</p></div>
                </div>
              )}
            </AnimatePresence>
          </section>

          {result.eligible.length > 0 && (
            <section aria-labelledby="passing">
              <h2 id="passing">{result.eligible.length} of {result.eligible.length + result.removed.length} dishes pass</h2>
              <div className="grid three">
                {result.eligible.map((d, i) => (
                  <motion.a key={d.recipe_id} href={`#/recipe/${d.recipe_id}`} className="card dish"
                    initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}>
                    <Initial name={d.name} />
                    <h3>{d.name}</h3>
                    <p className="meta">{d.ingredients.length} recorded ingredients · {DIET(d)}</p>
                    <p className="tag warn">{d.allergen_note}</p>
                    <p className="tag">Untested prototype</p>
                  </motion.a>
                ))}
              </div>
              <p className="fine">These prototype dishes have no photograph.</p>
            </section>
          )}

          {result.removed.length > 0 && (
            <section aria-labelledby="removed">
              <h2 id="removed">Left out</h2>
              <ul className="removed">
                {result.removed.map(d => (
                  <li key={d.recipe_id} className="card">
                    <a href={`#/recipe/${d.recipe_id}`}><strong>{d.name}</strong></a>
                    {d.reasons.map(r => <p key={r} className="meta">{r}</p>)}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </>
  )
}
