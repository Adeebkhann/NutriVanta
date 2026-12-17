import { ArrowLeft, CircleHelp, ExternalLink } from 'lucide-react'
import { api } from '../api'
import { Initial } from '../art'
import { Failure, Skeleton, useLoad } from '../ui'

const words = (s: string) => s.replace(/_/g, ' ')

export default function Recipe({ id, excluded }: { id: string; excluded: string[] }) {
  const { data: d, error, retry } = useLoad(() => api.recipe(id), id)
  if (error) return <><a className="link" href="#/prototypes"><ArrowLeft size={16} aria-hidden />Prototype dishes</a><Failure message={error} retry={retry} /></>
  if (!d) return <Skeleton cards={2} label="Loading recipe" />
  const hit = d.ingredient_records.filter(i => excluded.includes(i.food_id)).map(i => i.name)

  return (
    <article>
      <a className="link" href="#/prototypes"><ArrowLeft size={16} aria-hidden />Prototype dishes</a>
      <header className="recipe-head">
        <Initial name={d.name} />
        <div>
          <h1>{d.name}</h1>
          <p className="tag warn">Allergen status not confirmed</p>{' '}
          <p className="tag">Untested prototype</p>
          <p>{d.verification}</p>
          <p className="meta">Diet, from listed ingredients only: {d.dietary_tags.join(', ')}</p>
          <p className="fine">No photograph of this recipe. {d.serving_note}.</p>
        </div>
      </header>

      {hit.length > 0 && (
        <div className="panel panel-block" role="status">
          <CircleHelp size={22} aria-hidden />
          <p>This dish is left out by your filter: it lists {hit.join(', ')}.</p>
        </div>
      )}
      {d.problems.length > 0 && <div className="panel panel-block"><p>Can't be verified: {d.problems.join(' ')}</p></div>}

      <div className="split">
        <section className="card" aria-labelledby="ing">
          <h2 id="ing">Recorded ingredients</h2>
          <p className="fine">Raw weights as drafted. Nobody has weighed or cooked them.</p>
          <ul className="ingredients">
            {d.ingredient_records.map(i => (
              <li key={i.food_id}><span>{i.name}</span><span className="num">{i.authored_grams} g</span></li>
            ))}
            <li><span>Water, for cooking</span><span className="num">{d.water_ml} ml</span></li>
          </ul>
        </section>
        <section className="card" aria-labelledby="method">
          <h2 id="method">Preparation, as drafted</h2>
          <p>{d.method}</p>
          <p className="fine">Not tested. Cooking time, yield and food safety of this method are not verified.</p>
          <h3>Not known</h3>
          <ul>{d.missing.map(m => <li key={m}>{m}</li>)}</ul>
          <p className="fine">No calorie or nutrient totals are shown, because the recipe has never been measured.</p>
        </section>
      </div>

      <section className="card" aria-labelledby="allergens">
        <h2 id="allergens">Allergen data</h2>
        <p>"Not confirmed" means it may be present. Traces and cross-contact were never assessed.</p>
        <ul className="allergens">
          {d.allergens.map(a => (
            <li key={a.allergen}>
              <strong>{words(a.allergen)}</strong>
              <span className="tag warn">{a.status === 'contains' ? 'Contains' : 'Not confirmed'}</span>
              <span className="meta">{a.contains.length ? `Listed in: ${a.contains.join(', ')}` : `Unknown for: ${a.unknown.join(', ') || 'traces'}`}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="card" aria-labelledby="src">
        <h2 id="src">Food records and nutrient data availability</h2>
        <p>UK and US records, not Indian samples.</p>
        {d.ingredient_records.map(i => (
          <details key={i.food_id}>
            <summary>{i.name}{i.record && <span className="meta"> · {words(i.record.match)} match</span>}</summary>
            {i.record ? (
              <>
                <p>{i.record.description}. {i.record.match_reason}</p>
                <dl className="facts">
                  {Object.entries(i.record.nutrient_availability).map(([k, v]) => (
                    <div key={k}><dt>{k}</dt><dd>{v}</dd></div>
                  ))}
                </dl>
                <p className="meta">
                  {i.record.dataset}, {i.record.version}. Food ID {i.record.source_food_id}. {i.record.licence}.
                </p>
                <a className="link" href={i.record.url} target="_blank" rel="noreferrer">Source file<ExternalLink size={14} aria-hidden /></a>
              </>
            ) : <p>No eligible source record.</p>}
          </details>
        ))}
        <p className="fine">Recipe author: {d.author}. Checker: {d.checker ?? 'none'}.</p>
      </section>
    </article>
  )
}
