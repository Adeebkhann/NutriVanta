import { DishArt } from '../DishArt'
import { ArrowLeft, Clock, ExternalLink, ImageOff, Search, SlidersHorizontal, X } from 'lucide-react'
import { useTypewriter } from './Dietitian'
import { useEffect, useState } from 'react'
import { api, duration, KETO, QUALITY, variantText, type Account, type Card, type LibraryQuery, type Meal, type Quality } from '../api'
import { Favourite } from './Profile'
import { Failure, Skeleton, tint, useLoad } from '../ui'

const HINTS = ['bhindi', 'palak paneer', 'lentil soup', 'mango lassi', 'oats breakfast', 'avocado salad']

export const EMPTY_QUERY: LibraryQuery = {
  q: '', cuisine: '', meal: '', diet: 'non-vegetarian', tag: '', exclude: '', photo_only: false, quick: false, everyday: false, nutrition: false, page: 1,
  quality: '', highlight: '', keto: '',
}

export const Photo = ({ recipe, eager }: { recipe: Pick<Card, 'title' | 'photo'> & Partial<Pick<Card, 'meals' | 'cuisines' | 'diet' | 'main_ingredients'>> & { keto?: unknown }; eager?: boolean }) => recipe.photo
  ? <img className="dish-photo" src={recipe.photo.url} alt={recipe.photo.shows ? `Photo of this kind of dish: ${recipe.title}` : `Photo from the source page for ${recipe.title}`} loading={eager ? undefined : 'lazy'} />
  : <DishArt ingredients={recipe.main_ingredients} title={recipe.title} meals={recipe.meals} cuisines={recipe.cuisines} diet={recipe.diet} keto={typeof recipe.keto === 'object' ? (recipe.keto as { status?: string } | null)?.status : (recipe.keto as string | null | undefined)} />

const RecipeCard = ({ recipe }: { recipe: Card }) => {
  const ps = recipe.per_serving
  const spec = recipe.original_spec || recipe.collection.startsWith('NutriVanta')
  const place = [...recipe.cuisines.slice(0, 2), ...recipe.meals.slice(0, 1)].join(' · ')
  return (
    <a className="card dish recipe-card" href={`#/dish/${recipe.id}`}>
      <div className="photo-clip">
        <Photo recipe={recipe} />
        {(spec || recipe.keto || !!recipe.kinds?.length) && <span className="badges">
          {spec && <span className="badge spec">Original spec · not kitchen-tested</span>}
          {recipe.keto && <span className="badge tag">{KETO[recipe.keto]}</span>}
          {recipe.kinds?.map(k => <span key={k} className="badge">{k}</span>)}
        </span>}
      </div>
      <div className="card-body">
        <p className="kicker">{place || 'Cuisine and meal not stated'}</p>
        <h3>{recipe.title.replace(' (First-Party Keto Specification)', '')}</h3>
        <p className="facts-line">
          <span><Clock size={14} aria-hidden />{recipe.time_text || 'Time not stated'}{recipe.wait_minutes ? ` + ${duration(recipe.wait_minutes)} waiting` : ''}</span>
          <span>{recipe.diet.join(' · ')}</span>
        </p>
        {ps ? <p className="state ok">{ps.energy === null ? 'Energy not reported' : `${Math.round(ps.energy)} kcal`}{ps.protein === null ? '' : ` · ${Math.round(ps.protein)} g protein`} {ps.basis === 'serving' ? 'per serving' : 'whole recipe'}</p>
          : recipe.at_least ? <p className="state part">At least {Math.round(recipe.at_least.energy ?? 0)} kcal per serving · partial</p>
          : <p className="state unk">Nutrition not calculable</p>}
        {recipe.variant && <p className="meta">Without the animal food: {variantText(recipe.variant)}.</p>}
        {(recipe.quality !== 'insufficient' || recipe.highlights.length > 0) && <p className="quality">{[recipe.quality !== 'insufficient' ? QUALITY[recipe.quality] : '', ...recipe.highlights.map(h => `${h} (estimate)`)].filter(Boolean).join(' · ')}</p>}
        {recipe.photo && <p className="fine credit" title={`Photo: ${recipe.photo.creator}, ${recipe.photo.licence}`}>Photo: {recipe.photo.creator.slice(0, 40)}, {recipe.photo.licence}</p>}
      </div>
    </a>
  )
}

/* One order per visit: chosen on first load and kept for the browser session, so paging and returning to the page agree. */
const visitSeed = () => {
  try {
    const kept = sessionStorage.getItem('nv-recipe-order')
    if (kept) return kept
    const fresh = Math.random().toString(36).slice(2, 10)
    sessionStorage.setItem('nv-recipe-order', fresh)
    return fresh
  } catch { return Math.random().toString(36).slice(2, 10) }
}

export default function Library({ query, setQuery }: { query: LibraryQuery; setQuery: (q: LibraryQuery) => void }) {
  const options = useLoad(() => api.libraryOptions('non-vegetarian'), 'library-options')
  const [seed] = useState(visitSeed)
  const [typed, setTyped] = useState({ q: query.q, exclude: query.exclude })
  const hint = useTypewriter(HINTS, !typed.q)
  const key = JSON.stringify(query)
  const found = useLoad(() => api.library({ ...query, diet: 'non-vegetarian', keto: '', shuffle: seed }), key)

  // Search as you type, after a short pause.
  useEffect(() => {
    if (typed.q === query.q && typed.exclude === query.exclude) return
    const timer = setTimeout(() => setQuery({ ...query, ...typed, page: 1 }), 350)
    return () => clearTimeout(timer)
  }, [typed.q, typed.exclude])

  const change = (part: Partial<LibraryQuery>) => setQuery({ ...query, ...typed, page: 1, ...part })
  const select = (label: string, field: 'cuisine' | 'meal' | 'tag', list?: { name: string; count: number }[]) => (
    <label className="field">
      <span>{label}</span>
      <select value={query[field]} onChange={e => change({ [field]: e.target.value })}>
        <option value="">All</option>
        {list?.map(o => <option key={o.name} value={o.name}>{o.name} ({o.count})</option>)}
      </select>
    </label>
  )
  const pages = found.data ? Math.ceil(found.data.total / found.data.page_size) : 0
  const narrowed = [query.cuisine, query.meal, query.tag, query.quality, query.highlight, query.exclude].filter(Boolean).length
  const [open, setOpen] = useState(narrowed > 0)

  return (
    <>
      <header className="lib-head">
        <div>
          <p className="eyebrow">Recipes</p>
          <h1>Recipe explorer</h1>
          <p className="lede">Find a dish, then see what is inside.</p>
        </div>
      </header>

      <section className="card search-card" aria-label="Search and filters">
        <div className="search-bar">
          <Search size={20} aria-hidden className="sb-icon" />
          <input type="text" inputMode="search" autoComplete="off" aria-label="Dish or ingredient" maxLength={80} value={typed.q}
            placeholder={`Search a dish or ingredient, for example ${hint}`}
            onChange={e => setTyped({ ...typed, q: e.target.value })} />
          {typed.q && <button type="button" className="sb-clear" aria-label="Clear search" onClick={() => setTyped({ ...typed, q: '' })}><X size={16} aria-hidden /></button>}
          <button type="button" className="filters-btn" aria-expanded={open} onClick={() => setOpen(!open)}>
            <SlidersHorizontal size={16} aria-hidden />Filters{narrowed ? <b>{narrowed}</b> : null}
          </button>
        </div>
        <div className="chips">
          <button className={query.everyday ? 'chip on' : 'chip'} aria-pressed={query.everyday}
            onClick={() => change({ everyday: !query.everyday })}>Core-food meals</button>
          <button className={query.nutrition ? 'chip on' : 'chip'} aria-pressed={query.nutrition}
            onClick={() => change({ nutrition: !query.nutrition })}>With nutrition estimate</button>
          <button className={query.photo_only ? 'chip on' : 'chip'} aria-pressed={query.photo_only}
            onClick={() => change({ photo_only: !query.photo_only })}>With photo</button>
          <button className={query.quick ? 'chip on' : 'chip'} aria-pressed={query.quick}
            onClick={() => change({ quick: !query.quick })} title="Waiting time is included">30 min or less</button>
          <button className="link" onClick={() => { setTyped({ q: '', exclude: '' }); setQuery(EMPTY_QUERY) }}>Clear all</button>
        </div>
        {open && (
          <div className="filter-panel">
            <div className="filter-grid">
              <label className="field wide">
                <span>Leave out (separate with commas)</span>
                <input type="text" maxLength={120} value={typed.exclude} placeholder="for example onion, garlic"
                  onChange={e => setTyped({ ...typed, exclude: e.target.value })} />
              </label>
              {select('Cuisine', 'cuisine', options.data?.cuisines)}
              {select('Meal', 'meal', options.data?.meals)}
              {select('Contains', 'tag', options.data?.tags)}
              <label className="field">
                <span>Suitability</span>
                <select value={query.quality} onChange={e => change({ quality: e.target.value as LibraryQuery['quality'], everyday: false })}>
                  <option value="">All</option>
                  {(Object.keys(QUALITY) as Quality[]).map(k => <option key={k} value={k}>{QUALITY[k]}</option>)}
                </select>
              </label>
              <label className="field">
                <span>Protein and fibre (estimate)</span>
                <select value={query.highlight} onChange={e => change({ highlight: e.target.value as LibraryQuery['highlight'] })}>
                  <option value="">Any</option>
                  <option value="High protein">High protein</option>
                  <option value="High fibre">High fibre</option>
                </select>
              </label>
            </div>
          </div>
        )}
        {(() => {
          const active: [string, () => void][] = []
          if (query.q) active.push([`Search: ${query.q}`, () => { setTyped({ ...typed, q: '' }); setQuery({ ...query, q: '', page: 1 }) }])
          if (query.cuisine) active.push([`Cuisine: ${query.cuisine}`, () => change({ cuisine: '' })])
          if (query.meal) active.push([`Meal: ${query.meal}`, () => change({ meal: '' })])
          if (query.tag) active.push([`Contains: ${query.tag}`, () => change({ tag: '' })])
          if (query.exclude) active.push([`Leaving out: ${query.exclude}`, () => { setTyped({ ...typed, exclude: '' }); setQuery({ ...query, exclude: '', page: 1 }) }])
          if (query.quality) active.push([`Suitability: ${QUALITY[query.quality]}`, () => change({ quality: '' })])
          if (query.highlight) active.push([query.highlight, () => change({ highlight: '' })])
          return active.length > 0 && (
            <div className="chips" aria-label="Active filters">
              {active.map(([label, remove]) => <button type="button" key={label} className="chip on" aria-label={`Remove filter ${label}`} onClick={remove}>{label} ×</button>)}
            </div>
          )
        })()}

        {(query.exclude || typed.exclude) && <p className="fine">Leaving out an ingredient is a preference filter, not an allergy check.</p>}
      </section>

      {found.error && <Failure message={found.error} retry={found.retry} />}
      {!found.data && !found.error && <Skeleton cards={6} label="Searching recipes" />}
      {found.data && (
        <section aria-labelledby="results">
          <div className="section-head"><h2 id="results" role="status">{query.q || query.cuisine || query.meal || query.tag || query.exclude || query.quality || query.highlight || query.nutrition || query.photo_only || query.quick || query.everyday ? '' : 'All recipes · '}{found.data.total} {found.data.total === 1 ? 'recipe' : 'recipes'}</h2></div>
          {found.data.hidden_by_profile > 0 && <p className="meta">{found.data.hidden_by_profile} recipes are hidden by your saved food
            pattern and the foods you never include. <a href="#/profile">Edit profile</a></p>}
          {found.data.total === 0 && <div className="panel panel-neutral"><ImageOff size={20} aria-hidden /><p>Nothing in the library matches. This is a gap in the library, not a sign that no such dish exists.{query.everyday && ' “Core-food meals only” is on and hides desserts, drinks and some dishes.'}</p>
            {query.everyday && <button type="button" className="btn secondary small" onClick={() => change({ everyday: false })}>Show all recipes</button>}</div>}
          <div className="grid stagger">{found.data.recipes.map(r => <RecipeCard key={r.id} recipe={r} />)}</div>
          {pages > 1 && (
            <div className="actions pager">
              <button className="btn secondary" disabled={query.page <= 1} onClick={() => { change({ page: query.page - 1 }); window.scrollTo(0, 0) }}>Previous</button>
              <span>Page {found.data.page} of {pages}</span>
              <button className="btn secondary" disabled={query.page >= pages} onClick={() => { change({ page: query.page + 1 }); window.scrollTo(0, 0) }}>Next</button>
            </div>
          )}
        </section>
      )}
      <p className="fine"><a href="#/prototypes">Prototype dishes with food-record checks</a></p>
    </>
  )
}

/* The three macronutrients by weight, from the estimate's own figures. No target, score or energy conversion. */
function Macros({ columns, values }: { columns: string[]; values: (number | null)[] }) {
  const parts = [['Protein', 'var(--protein)'], ['Carbohydrate', 'var(--carbs)'], ['Fat', 'var(--fat)']].map(([name, colour]) => ({
    name, colour, grams: values[columns.findIndex(c => c.toLowerCase().startsWith(name.toLowerCase()))],
  }))
  const total = parts.reduce((sum, p) => sum + (p.grams ?? 0), 0)
  if (parts.some(p => p.grams === null || p.grams === undefined) || !total) return null
  return (
    <figure style={{ margin: 0 }}>
      <div className="macro-bar" aria-hidden>{parts.map(p => <i key={p.name} style={{ flex: p.grams!, background: p.colour }} />)}</div>
      <ul className="legend">
        {parts.map(p => <li key={p.name}><b style={{ background: p.colour }} aria-hidden />{p.name} {p.grams} g · {Math.round((p.grams! / total) * 100)}%</li>)}
      </ul>
      <figcaption className="fine">Share of the protein, carbohydrate and fat by weight. Not a target.</figcaption>
    </figure>
  )
}

type DetailProps = { id: string; account: Account | null; onAccount: (a: Account, restart: boolean) => void; from: 'plan' | 'explore' | 'keto'; selectedMeal?: Meal | null }

export function DishDetail({ id, account, onAccount, from, selectedMeal }: DetailProps) {
  const { data: d, error, retry } = useLoad(() => api.libraryRecipe(id), id)
  const [tab, setTab] = useState<'ingredients' | 'steps'>('ingredients')
  const backLabel = from === 'plan' ? 'Back to your meal plan' : from === 'keto' ? 'Back to Keto recipes' : 'Recipe explorer'
  const back = <a className="link" href={`#/${from}`}><ArrowLeft size={16} aria-hidden />{backLabel}</a>
  const mealMatch = selectedMeal?.recipe?.id === id ? selectedMeal : null
  if (error) return <>{back}<Failure message={error} retry={retry} /></>
  if (!d) return <Skeleton cards={2} label="Loading recipe" />

  return (
    <article>
      {back}
      <header className="dish-head">
        <figure>
          <Photo recipe={d} />
          {d.photo && (
            <figcaption className="fine">
              Photo: {d.photo.creator}. <a href={d.photo.page_url} target="_blank" rel="noreferrer">Source file</a>,{' '}
              {d.photo.licence_url ? <a href={d.photo.licence_url} target="_blank" rel="noreferrer">{d.photo.licence}</a> : d.photo.licence}. Resized.{' '}
              {d.photo.shows ? 'It shows this kind of dish, not this recipe as cooked.' : 'It is the photo the recipe\'s source page shows; the cooked result may differ.'}
            </figcaption>
          )}
        </figure>
        <div>
          <h1>{d.title}</h1>
          {account && !account.missing && <Favourite id={d.id} account={account} onAccount={onAccount} />}
          {d.description && <p>{d.description}</p>}
        <dl className="tiles">
          <div><dt>Cuisine</dt><dd>{d.cuisines.join(', ') || 'Not stated'}</dd></div>
          <div><dt>Meal</dt><dd>{d.meals.join(', ') || 'Not stated'}</dd></div>
          <div><dt>Time</dt><dd>{d.time_text ?? 'Not stated'}</dd></div>
          {d.wait_minutes > 0 && <div><dt>Waiting</dt><dd>About {duration(d.wait_minutes)} of {d.waits.join(' and ')}</dd></div>}
          <div><dt>Servings</dt><dd>{d.servings ?? 'Not stated'}</dd></div>
          <div><dt>Diet</dt><dd>{d.diet.join(', ')} (from ingredient names)</dd></div>
          <div><dt>Ingredient tags</dt><dd>{d.ingredient_tags.join(', ') || 'None'}</dd></div>
        </dl>
        {d.contains_alcohol && <p className="tag warn">Contains alcohol</p>}
        {d.missing.length > 0 && <p className="meta">Missing from the source: {d.missing.join(', ')}.</p>}
        </div>
      </header>

      {d.unsuitable.length > 0 && (
        <div className="panel panel-caution" role="alert">
          <p><strong>Unsuitable for your restrictions:</strong> {d.unsuitable.join('; ')}.</p>
        </div>
      )}
      {mealMatch && (
        <section className="card" aria-labelledby="recommended-why">
          <h2 id="recommended-why">Why this meal was suggested for you ({mealMatch.label})</h2>
          <ul>{mealMatch.reasons.map(r => <li key={r}>{r}</li>)}</ul>
          {mealMatch.portion && (
            <p className="tag">
              Your planned portion: {mealMatch.portion.servings} {mealMatch.portion.servings > 1 ? 'servings' : 'serving'}
              {mealMatch.portion.grams && ` (about ${mealMatch.portion.grams} g)`}
              {mealMatch.portion.energy !== null && ` · about ${Math.round(mealMatch.portion.energy)} kcal`}
              {account?.assessment?.target && ` toward your ${account.assessment.target[0] === account.assessment.target[1] ? account.assessment.target[0] : `${account.assessment.target[0]}–${account.assessment.target[1]}`} kcal daily estimate`}.
            </p>
          )}
        </section>
      )}
      {d.variant && (
        <div className="panel panel-neutral">
          <p><strong>Without the animal food:</strong> {variantText(d.variant)}. The recipe offers this itself. The nutrition estimate and
            allergen list below still describe the recipe as written.</p>
        </div>
      )}
      <section className="card" aria-labelledby="suitability">
        <h2 id="suitability">{d.quality.label}</h2>
        <ul>{d.quality.reasons.map(x => <li key={x}>{x}</li>)}</ul>
        {d.quality.notes.length > 0 && <p className="meta">{d.quality.notes.join(' ')}</p>}
        {d.highlights.length > 0 && <p className="tag">{d.highlights.join(' · ')} (from this app’s estimate)</p>}
        <p className="fine">Based on what the recipe lists and, where it can be estimated, amounts per serving set against the UK
          front-of-pack <a href="https://www.gov.uk/government/publications/nutrition-labelling" target="_blank" rel="noreferrer">“high” levels</a>.
          It is not a health or medical judgement.</p>
      </section>

      <div className="panel panel-caution">
        <p>
          <strong>Allergens: </strong>
          {d.allergens.length ? `ingredient names suggest ${d.allergens.join(', ')}. ` : 'none recognised in the ingredient names. '}
          This is not a complete check and never means the dish is free from an allergen.
          {d.unknown_contents.length > 0 && ` Contents not known for: ${d.unknown_contents.join(', ')}.`}
        </p>
      </div>

      <section className="card" aria-label="Recipe">
        <div className="segmented" role="group" aria-label="Recipe view">
          {(['ingredients', 'steps'] as const).map(t => (
            <button key={t} className={tab === t ? 'chip on' : 'chip'} aria-pressed={tab === t} onClick={() => setTab(t)}>
              {t === 'ingredients' ? 'Ingredients' : 'Preparation'}
            </button>
          ))}
        </div>
        {tab === 'ingredients' ? (
          mealMatch?.portion ? (
            <>
              <p className="meta">Scaled for your {mealMatch.portion.servings} {mealMatch.portion.servings > 1 ? 'servings' : 'serving'} (the whole recipe makes {mealMatch.portion.recipe_servings}).</p>
              <ul className="method">
                {mealMatch.portion.ingredients.map((i, n) => (
                  <li key={n}>
                    {i.text}
                    {i.kind === 'scaled' && i.grams !== null && ` (${i.grams} g)`}
                    {i.kind === 'grams' && i.grams !== null && ` (about ${i.grams} g)`}
                    {i.kind === 'whole' && ' (whole recipe amount, not rescaled)'}
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <ul className="method">
              {d.ingredients.map((i, n) => i.group ? <li key={n} className="group"><strong>{i.group}</strong></li> : <li key={n}>{i.text}</li>)}
            </ul>
          )
        ) : <ol className="method">{d.steps.map((s, n) => <li key={n}>{s}</li>)}</ol>}
      </section>

      <section className="card" aria-labelledby="serving">
        <h2 id="serving">Estimated nutrition {d.nutrition.available && d.nutrition.basis === 'recipe' ? 'for the whole recipe' : 'per serving'}</h2>
        {!d.nutrition.available ? (
          <>
            <p>Not available. An estimate is shown only when every ingredient that matters can be weighed and matched.</p>
            <ul>{d.nutrition.reasons.slice(0, 5).map(r => <li key={r}>{r}</li>)}</ul>
          </>
        ) : (
          <>
            <p className="energy">
              <strong>{d.nutrition.per_serving[0] === null ? 'not reported' : Math.round(d.nutrition.per_serving[0])}</strong>
              <span className="meta">kcal {d.nutrition.basis === 'serving' ? 'per serving' : 'in the whole recipe'} (estimate)</span>
            </p>
            <Macros columns={d.nutrition.columns} values={d.nutrition.per_serving} />
            <dl className="tiles">
              {d.nutrition.columns.map((c, i) => d.nutrition.available && (
                <div key={c}><dt>{c}</dt><dd>{d.nutrition.per_serving[i] ?? 'not reported'}</dd></div>
              ))}
            </dl>
            <p className="meta">{d.nutrition.servings ? `Taking ${d.nutrition.servings} servings.` : 'The source does not say how many it serves, so this is the total for everything listed. Divide it by the servings you get.'} Calculated from raw ingredient weights using {d.nutrition.datasets.join(', ')}.{' '}
              {d.nutrition.salt_unknown && 'Salt added to taste is not included in the sodium figure. '}
              Not measured: cooking losses, oil left in the pan and your own portion size will change it.</p>
            <details>
              <summary>How this was worked out</summary>
              <ul className="method">{d.nutrition.rows.map((r, i) => <li key={i}>{r.ingredient} → {r.grams} g of {r.food}</li>)}</ul>
              {d.nutrition.not_counted.length > 0 && <p className="meta">Not counted (small, optional or to taste): {d.nutrition.not_counted.join('; ')}.</p>}
              <p className="meta">Where the recipe gives a range or a choice (“1–2 spoons”, “milk or water”), the middle or the first is used.</p>
            </details>
          </>
        )}
      </section>

      {d.keto && (
        <section className="card" aria-labelledby="keto">
          <h2 id="keto">{d.keto.label ?? 'Carbohydrate'}</h2>
          <dl className="tiles">
            <div><dt>Total carbohydrate</dt><dd>{d.keto.carbs.total ?? 'not reported'} g</dd></div>
            <div><dt>Fibre</dt><dd>{d.keto.carbs.fibre === null ? 'not reported' : `${d.keto.carbs.fibre} g`}</dd></div>
            <div><dt>Net carbohydrate</dt><dd>{d.keto.carbs.net === null ? 'not calculated' : `${d.keto.carbs.net} g`}</dd></div>
            <div><dt>Energy from carbohydrate</dt><dd>{d.keto.carbs.energy_share === null ? 'not calculated' : `${Math.round(d.keto.carbs.energy_share * 100)}%`}</dd></div>
          </dl>
          <p>{d.keto.note}</p>
          <p className="fine">
            Ketogenic is taken as at most {d.keto.limits.keto * 100}% of energy from carbohydrate and low-carb as under {d.keto.limits.low_carb * 100}%,
            using total carbohydrate: <a href={d.keto.source.url} target="_blank" rel="noreferrer">{d.keto.source.name}</a>. Those figures
            describe a whole day’s eating; here they are applied to one dish.
            {d.keto.carbs.net_method ? ` ${d.keto.carbs.net_method}` : ' Net carbohydrate is left out because a fibre figure is missing or not comparable.'}
          </p>
        </section>
      )}
      <section className="card" aria-labelledby="evidence">
        <h2 id="evidence">Food-table values for some ingredients</h2>
        {d.evidence.rows.length === 0
          ? <p>No ingredient in this recipe matched a checked food record, so no values are shown.</p>
          : (
            <>
              <p>
                {d.evidence.rows.length} of {d.evidence.ingredient_count} ingredients matched. Values are per 100 g of the
                food named in the table, not of this dish.
              </p>
              <div className="table-wrap calc" tabIndex={0} role="region" aria-label="Food-table values">
                <table>
                  <thead><tr><th scope="col">Food record</th>{d.evidence.columns.map(c => <th key={c} scope="col">{c}</th>)}</tr></thead>
                  <tbody>
                    {d.evidence.rows.map(r => (
                      <tr key={r.source.food_id}>
                        <th scope="row">
                          <a href={r.source.url} target="_blank" rel="noreferrer">{r.food}</a>
                          <span className="fine">
                            {' '}· {r.source.dataset_version ?? r.source.dataset} ({r.source.licence})
                            {r.source.match_confidence && ` · ${r.source.match_confidence === 'exact' ? 'Exact match' : 'Equivalent record'}`}
                          </span>
                          {r.source.uncertainty_note && <span className="fine" style={{ display: 'block' }}>{r.source.uncertainty_note}</span>}
                        </th>
                        {r.values.map((v, n) => <td key={n}>{v ?? 'not reported'}</td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        
      </section>

      {d.rag_notes && d.rag_notes.length > 0 && (
        <section className="card" aria-labelledby="rag-notes">
          <h2 id="rag-notes">Nutritional context from verified sources</h2>
          <p className="meta">Passages retrieved from NutriVanta’s approved nutrition library (no AI generation).</p>
          <ul className="sources">
            {d.rag_notes.map((n, idx) => (
              <li key={idx} className="source">
                <span className="source-n">{idx + 1}</span>
                <div>
                  <p className="eyebrow">{n.topic}</p>
                  <blockquote>{n.quote}</blockquote>
                  <p className="fine">
                    <a href={n.source.source_url} target="_blank" rel="noreferrer">{n.source.title}</a>
                    {n.page_number && ` · p. ${n.page_number}`}
                    {n.section_heading && ` · ${n.section_heading}`} · {n.source.licence_name}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {d.alternatives.length > 0 && (
        <section aria-labelledby="alternatives">
          <h2 id="alternatives">Similar recipes</h2>
          <p className="fine">Chosen by shared ingredients and meal type, not by nutrition or allergens.</p>
          <div className="grid stagger">{d.alternatives.map(r => <RecipeCard key={r.id} recipe={r} />)}</div>
        </section>
      )}

      {d.source.url ? (
        <p className="fine">
          Recipe: “{d.title}” by {d.source.authors}, <a href={d.source.url} target="_blank" rel="noreferrer">{d.source.name}<ExternalLink size={12} aria-hidden /></a>{' '}
          (<a href={d.source.history_url} target="_blank" rel="noreferrer">history</a>, revision {d.source.revision}, retrieved {d.source.retrieved}),{' '}
          <a href={d.source.licence_url} target="_blank" rel="noreferrer">{d.source.licence}</a>. {d.source.changes}
        </p>
      ) : <p className="fine">Recipe: “{d.title}”, {d.source.name}. {d.source.authors}.</p>}
    </article>
  )
}
