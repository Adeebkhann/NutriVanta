import { RefreshCw, Shuffle, SlidersHorizontal } from 'lucide-react'
import { motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { api, duration, KETO, QUALITY, variantText, type Account, type DayTotals, type Diet, type Meal, type Plan, type PlanPrefs, type PlanRequest, type Portion, type Profile, type Slot, type WeekPlan } from '../api'
import { EnergyEstimate } from '../assessment'
import { Failure, Skeleton, useLoad } from '../ui'
import { DIET_NAMES } from './Profile'
import { Photo } from './Library'

export type Day = { prefs: PlanPrefs; keep: Partial<Record<Slot, string>>; shown: string[]; variation: number }

export const EMPTY_PLAN: Day = {
  prefs: { diet: 'vegetarian', eggs: false, cuisines: [], excluded: '', likes: '', have: '', max_minutes: 0, everyday: true, keto: false, make_ahead: false,
    times: { breakfast: '08:00', lunch: '13:00', snack: '17:00', dinner: '20:00' },
    slots: ['breakfast', 'lunch', 'snack', 'dinner'] },
  keep: {}, shown: [], variation: 0,
}
/* Today's choices start from the saved profile. Saved exclusions, dislikes and favourites are not copied here:
   the server applies them to every request. */
export const dayFrom = (p: Profile | null): Day => !p ? EMPTY_PLAN : {
  ...EMPTY_PLAN,
  prefs: { ...EMPTY_PLAN.prefs, diet: p.diet, eggs: p.eggs, max_minutes: p.max_minutes, everyday: p.everyday, keto: p.keto, make_ahead: p.make_ahead, times: p.times, slots: p.slots },
}
const SLOT_NAMES: Record<Slot, string> = { breakfast: 'Breakfast', lunch: 'Lunch', snack: 'Snack', dinner: 'Dinner' }
const QUICK_CUISINES = ['Indian', 'South Indian', 'North Indian']

const picks = (plan: Plan) => Object.fromEntries(plan.meals.flatMap(m => m.recipe ? [[m.slot, m.recipe.id]] : []))

const fmtAmount = (v: number | null | undefined, unit: string) =>
  v === null || v === undefined ? `${unit} not reported` : `${Math.round(v)} ${unit}`

const comparisonText = (totals: DayTotals) => {
  const c = totals.comparison
  if (!c) return ''
  const target = c.target[0] === c.target[1]
    ? `${c.target[0].toLocaleString('en-IN')} kcal`
    : `${c.target[0].toLocaleString('en-IN')} to ${c.target[1].toLocaleString('en-IN')} kcal`
  if (c.status === 'close') return `Target comparison: counted meals are close to your ${target} estimate.`
  if (c.status === 'below') return `Target comparison: counted meals are about ${Math.abs(c.difference ?? 0).toLocaleString('en-IN')} kcal below your ${target} estimate (portions stop at 2 servings).`
  if (c.status === 'above') return `Target comparison: counted meals are about ${(c.difference ?? 0).toLocaleString('en-IN')} kcal above your ${target} estimate.`
  return `Target comparison: cannot compare the full day against your ${target} estimate because ${totals.meals - totals.counted} of ${totals.meals} meals have no per-serving estimate.`
}

function DayTotalsBox({ totals }: { totals: DayTotals }) {
  const k = totals.keto
  const ketoText = k && (
    k.status === 'complete_ketogenic'
      ? `Complete ketogenic daily plan: ${Math.round((k.carb_share ?? 0) * 100)}% of energy (${k.carbohydrate_g} g) from carbohydrate, all meals counted from stated weights.`
      : k.status === 'candidate_plan'
        ? `Keto-compatible recipe candidates (${Math.round((k.carb_share ?? 0) * 100)}% of counted energy, ${k.carbohydrate_g} g carbohydrate), not a complete ketogenic daily plan (incomplete day or cup/spoon estimates).`
        : k.status === 'exceeds_keto'
          ? `Exceeds the 10% ketogenic carbohydrate limit (${Math.round((k.carb_share ?? 0) * 100)}% of counted energy, ${k.carbohydrate_g} g).`
          : 'Daily ketogenic carbohydrate share could not be verified because meals lack estimates.'
  )
  return (
    <div className="panel panel-caution">
      <div>
        <p>
          {totals.counted === 0
            ? 'None of these dishes has a per-serving estimate, so nothing can be added up.'
            : `Counted from ${totals.counted} of ${totals.meals} meals: about ${fmtAmount(totals.energy, 'kcal')}, ${fmtAmount(totals.protein, 'g protein')}, ${fmtAmount(totals.carbohydrate, 'g carbohydrate')}, ${fmtAmount(totals.fat, 'g fat')}, ${fmtAmount(totals.fibre, 'g fibre')}.`}
          {totals.comparison && ` ${comparisonText(totals)}`}
          {ketoText && ` ${ketoText}`}
        </p>
        <p className="fine">
          This is not a full day’s total if any meal lacks an estimate or you eat anything else. Servings go from half to two of
          each recipe; where a meal has an estimate, measurable ingredient quantities are scaled to your portion.
        </p>
      </div>
    </div>
  )
}

function RecipeText({ id, portion }: { id: string; portion: Portion | null }) {
  const { data: d, error, retry } = useLoad(() => api.libraryRecipe(id), id)
  if (error) return <Failure message={error} retry={retry} />
  if (!d) return <Skeleton cards={1} label="Loading ingredients and preparation" />
  return (
    <>
      <p className="panel panel-caution">
        Allergens: {d.allergens.length ? `ingredient names suggest ${d.allergens.join(', ')}. ` : 'none recognised in the ingredient names. '}
        This never means the dish is free from an allergen.
        {d.unknown_contents.length > 0 && ` Contents not known for: ${d.unknown_contents.join(', ')}.`}
      </p>
      <h3>Ingredients</h3>
      {portion ? (
        <>
          <p className="meta">Scaled for {portion.servings} {portion.servings > 1 ? 'servings' : 'serving'} (the whole recipe makes {portion.recipe_servings}).</p>
          <ul className="method">
            {(portion.ingredients ?? []).map((i, n) => (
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
        <>
          <p className="meta">Whole recipe quantities{d.servings ? ` (makes ${d.servings})` : ''}.</p>
          <ul className="method">{d.ingredients.map((i, n) => i.group ? <li key={n} className="group"><strong>{i.group}</strong></li> : <li key={n}>{i.text}</li>)}</ul>
        </>
      )}
      <h3>Preparation</h3>
      <ol className="method">{d.steps.map((s, n) => <li key={n}>{s}</li>)}</ol>
      <p className="fine">
        {d.source.url
          ? <>Recipe by {d.source.authors}, <a href={d.source.url} target="_blank" rel="noreferrer">{d.source.name}</a>,{' '}
            <a href={d.source.licence_url} target="_blank" rel="noreferrer">{d.source.licence}</a>. {d.source.changes}</>
          : <>{d.source.name}. {d.source.authors}.</>}
        {d.photo && <> Photo: {d.photo.creator}, <a href={d.photo.page_url} target="_blank" rel="noreferrer">source file</a>, {d.photo.licence}.</>}
      </p>
    </>
  )
}

function MealCard({ meal, busy, onSwap, onSelectMeal, prefix = '' }: { meal: Meal; busy: boolean; onSwap?: (slot: Slot, to: string | null) => void; onSelectMeal?: (m: Meal) => void; prefix?: string }) {
  const [open, setOpen] = useState(false)
  const r = meal.recipe
  useEffect(() => setOpen(false), [r?.id])
  const heading = `${prefix}meal-${meal.slot}`
  const TitleTag = prefix ? 'h3' : 'h2'

  return (
    <motion.li className="card meal" aria-labelledby={heading} key={r?.id ?? meal.slot} initial={{ opacity: 0, x: 18 }}
      animate={{ opacity: 1, x: 0 }} transition={{ duration: .32 }}>
      {r && <Photo recipe={r} eager />}
      <div>
        <p className="eyebrow">{meal.label} · {meal.time}{meal.start_by && ` · start by ${meal.start_by}`}</p>
        <TitleTag id={heading}>{r ? <a href={`#/dish/${r.id}`} onClick={() => onSelectMeal?.(meal)}>{r.title}</a> : `No ${meal.label.toLowerCase()} suggestion`}</TitleTag>
        {meal.note && <p className="tag warn" role="status">{meal.note}</p>}
        {r && (
          <>
            <p className="meta">{[...r.cuisines, r.time_text ?? 'Cooking time not stated', ...(r.wait_minutes ? [`about ${duration(r.wait_minutes)} waiting`] : [])].join(' · ')}</p>
            {r.variant && <p className="meta">Without the animal food: {variantText(r.variant)}.</p>}
            {r.keto && <p className="tag">{KETO[r.keto]}</p>}
            <p className="meta">{[QUALITY[r.quality], ...r.highlights.map(h => `${h} (estimate)`)].join(' · ')}</p>
            {meal.portion
              ? (
                <>
                  <p className="tag">
                    Your portion: {meal.portion.servings} {meal.portion.servings > 1 ? 'servings' : 'serving'}{meal.portion.grams && ` (about ${meal.portion.grams} g)`}; the whole recipe makes {meal.portion.recipe_servings}. About {fmtAmount(meal.portion.energy, 'kcal')} · {fmtAmount(meal.portion.protein, 'g protein')} · {fmtAmount(meal.portion.carbohydrate, 'g carbohydrate')} · {fmtAmount(meal.portion.fat, 'g fat')} · {fmtAmount(meal.portion.fibre, 'g fibre')} (estimate)
                  </p>
                  {(meal.portion.not_known?.length ?? 0) > 0 && <p className="fine">Not counted in this meal’s estimate: {meal.portion.not_known.join(', ')}.</p>}
                </>
              )
              : r.per_serving && (
                <p className="tag">
                  About {fmtAmount(r.per_serving.energy, 'kcal')} · {fmtAmount(r.per_serving.protein, 'g protein')} {r.per_serving.basis === 'serving' ? 'per serving' : 'in the whole recipe'} (estimate)
                </p>
              )}
            {meal.missing.length > 0 && <p className="fine">Not available for this recipe: {meal.missing.join(', ')}.</p>}
            <details>
              <summary>Why this one</summary>
              <ul className="fine">{meal.reasons.map(x => <li key={x}>{x}</li>)}</ul>
            </details>
            <div className="actions">
              {onSwap && (
                <button className="btn secondary" disabled={busy} onClick={() => onSwap(meal.slot, null)} aria-label={`Swap ${meal.label.toLowerCase()}`}>
                  <Shuffle size={16} aria-hidden />Swap
                </button>
              )}
              <button className="btn secondary" aria-expanded={open} onClick={() => setOpen(!open)}>
                {open ? 'Hide recipe' : 'Ingredients and preparation'}
              </button>
            </div>
            {onSwap && meal.alternatives.length > 0 && (
              <>
                <p className="meta">Or choose instead</p>
                <div className="alternatives">
                  {meal.alternatives.map(a => (
                    <button key={a.id} className="chip" disabled={busy} onClick={() => onSwap(meal.slot, a.id)}>
                      {a.photo ? <img className="thumb" src={a.photo.url} alt="" /> : <span className="thumb" aria-hidden />}{a.title}
                    </button>
                  ))}
                </div>
              </>
            )}
            {r.photo && <p className="fine">Photo: {r.photo.creator.slice(0, 60)}, {r.photo.licence}</p>}
            {r.collection && <p className="fine">Source: {r.collection} (CC BY-SA 4.0)</p>}
          </>
        )}
      </div>
      {r && open && <div className="meal-body"><RecipeText id={r.id} portion={meal.portion} /></div>}
    </motion.li>
  )
}

type Props = { day: Day; setDay: (d: Day) => void; account: Account; onAccount: (a: Account, restart: boolean) => void; onSelectMeal?: (m: Meal) => void }

export default function Planner(props: Props) {
  const { account, onAccount } = props
  const [error, setError] = useState('')
  if (!account.missing) return <DayPlan {...props} />
  return (
    <>
      <h1>Your day of meals</h1>
      <Failure message="Your saved profile couldn't be found, so no day was planned. Anything you chose to leave out is not being applied." />
      <div className="actions">
        <button className="btn primary" onClick={() => api.deleteProfile().then(a => onAccount(a, true), e => setError((e as Error).message))}>
          Start again without a saved profile
        </button>
      </div>
      {error && <Failure message={error} />}
    </>
  )
}

function DayPlan({ day, setDay, account, onSelectMeal }: Props) {
  const { prefs } = day
  const saved = account.profile
  const options = useLoad(api.libraryOptions, 'library-options')
  const [typed, setTyped] = useState({ excluded: prefs.excluded, likes: prefs.likes, have: prefs.have })
  const [mode, setMode] = useState<'day' | 'week'>('day')
  const [plan, setPlan] = useState<Plan | null>(null)
  const [weekPlan, setWeekPlan] = useState<WeekPlan | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(true)
  const latest = useRef(0)
  const [adjusting, setAdjusting] = useState(false)  // phones: the choices are folded away above the meals
  const wide = useRef(matchMedia('(min-width: 1024px)')).current
  const [isWide, setIsWide] = useState(wide.matches)
  useEffect(() => {
    const changed = () => setIsWide(wide.matches)
    wide.addEventListener('change', changed)
    return () => wide.removeEventListener('change', changed)
  }, [])
  const last = useRef<PlanRequest | null>(null)

  // Only the newest request is shown; an older reply can never overwrite a newer restriction.
  const run = async (request: PlanRequest, targetMode: 'day' | 'week' = mode) => {
    const n = ++latest.current
    last.current = request
    setBusy(true)
    setError(null)
    try {
      if (targetMode === 'week') {
        const result = await api.week({ ...request, keep: {}, swap: null, to: null, shown: [] })
        if (n !== latest.current) return
        setWeekPlan(result)
      } else {
        const result = await api.plan(request)
        if (n !== latest.current) return
        setPlan(result)
        const keep = picks(result)
        setDay({ prefs: { ...prefs, ...typed }, keep, variation: request.variation,
          shown: [...new Set([...request.shown, ...Object.values(keep)])].slice(-200) })
      }
    } catch (e) {
      if (n !== latest.current) return
      setPlan(null)  // never leave a day or week on screen that may break a choice just made
      setWeekPlan(null)
      setError((e as Error).message)
    }
    setBusy(false)
  }

  const request = (part: Partial<PlanRequest> = {}): PlanRequest =>
    ({ ...prefs, ...typed, keep: day.keep, swap: null, to: null, shown: day.shown, variation: day.variation, ...part })

  // Opening the page shows the same day or week again; a changed choice re-checks it.
  const choices = JSON.stringify(prefs)
  useEffect(() => { setPlan(null); setWeekPlan(null); void run(request(), mode) }, [choices, mode])

  // Typed boxes apply after a short pause. Liked or available foods change what is picked, so those start afresh.
  useEffect(() => {
    if (typed.excluded === prefs.excluded && typed.likes === prefs.likes && typed.have === prefs.have) return
    const timer = setTimeout(() => {
      const afresh = typed.likes !== prefs.likes || typed.have !== prefs.have
      setDay({ ...day, prefs: { ...prefs, ...typed }, keep: afresh ? {} : day.keep })
    }, 500)
    return () => clearTimeout(timer)
  }, [typed.excluded, typed.likes, typed.have])

  const change = (part: Partial<PlanPrefs>) => setDay({ ...day, prefs: { ...prefs, ...typed, ...part } })
  const toggleCuisine = (name: string) =>
    change({ cuisines: prefs.cuisines.includes(name) ? prefs.cuisines.filter(c => c !== name) : [...prefs.cuisines, name] })
  const cuisines = [...new Set([...QUICK_CUISINES, ...prefs.cuisines])]
  const text = (label: string, field: 'excluded' | 'likes' | 'have', placeholder: string, max: number) => (
    <label className="field wide">
      <span>{label}</span>
      <input type="text" maxLength={max} value={typed[field]} placeholder={placeholder}
        onChange={e => setTyped({ ...typed, [field]: e.target.value })} />
    </label>
  )

  return (
    <>
      <header className="page-head">
        <p className="eyebrow">Meal planning</p>
        <h1>{mode === 'week' ? 'Your 7-day meal plan' : 'Your day of meals'}</h1>
        <p className="lede">Suggestions from the recipe library. Every choice is optional.</p>
        <p className="fine">
          Not a medical plan. Figures are estimates, the day is not checked for nutritional completeness, and it is not
          checked for allergies. Recipes are written by volunteers and untested.
        </p>
        <div className="segmented" role="group" aria-label="Plan view" style={{ marginTop: 'var(--s3)' }}>
          <button className={mode === 'day' ? 'chip on' : 'chip'} aria-pressed={mode === 'day'} onClick={() => setMode('day')}>One day</button>
          <button className={mode === 'week' ? 'chip on' : 'chip'} aria-pressed={mode === 'week'} onClick={() => setMode('week')}>7-day plan</button>
        </div>
      </header>

      <div className="planner">
      <div className="choices">
      <section className="card" aria-label="Your saved choices">
        {saved ? (
          <>
            <p><strong>Using your profile{saved.display_name && `, ${saved.display_name}`}.</strong> <a href="#/profile">Edit profile</a></p>
            <dl className="facts">
              <div><dt>Never included</dt><dd>{saved.exclusions.join(', ') || (saved.no_exclusions ? 'Nothing, as you told us' : 'Not told')}</dd></div>
              <div><dt>Avoided where possible</dt><dd>{saved.dislikes.join(', ') || 'None saved'}</dd></div>
              <div><dt>Chosen more often</dt><dd>{[...saved.cuisines, ...saved.favourite_foods, ...saved.favourite_dishes.map(d => d.title)].join(', ') || 'None saved'}</dd></div>
              <div><dt>Diet</dt><dd>{DIET_NAMES[saved.diet]}{saved.diet !== 'vegan' && (saved.eggs ? ', egg included' : ', no egg')}</dd></div>
            </dl>
          </>
        ) : (
          <div className="stack">
            <p><strong>Start with your profile.</strong> Three short steps: what you eat, what to leave out and when you eat. Your
              meals then follow it. The meals shown without a profile use only the choices for today.</p>
            <a className="btn primary" href="#/profile">Set up your profile</a>
          </div>
        )}
      </section>
      <button className="btn secondary choices-toggle" aria-expanded={adjusting} onClick={() => setAdjusting(!adjusting)}>
        <SlidersHorizontal size={16} aria-hidden />{adjusting ? 'Hide today’s choices' : 'Adjust today’s choices'}
      </button>
      {(isWide || adjusting) && (
      <section className="card filters" aria-label="Choices for today">
        <fieldset className="cuisine-pick">
          <legend>Only these cuisines (none chosen means any)</legend>
          <div className="chips">
            {cuisines.map(c => <button key={c} className={prefs.cuisines.includes(c) ? 'chip on' : 'chip'}
              aria-pressed={prefs.cuisines.includes(c)} onClick={() => toggleCuisine(c)}>{c}</button>)}
            <select aria-label="Add another cuisine" value="" onChange={e => e.target.value && toggleCuisine(e.target.value)}>
              <option value="">More cuisines…</option>
              {options.data?.cuisines.filter(c => !cuisines.includes(c.name)).map(c => <option key={c.name} value={c.name}>{c.name}</option>)}
            </select>
          </div>
        </fieldset>
        <div className="filter-grid">
          {text(saved?.exclusions.length ? 'Also leave out today' : 'Leave out (separate with commas)', 'excluded', 'for example onion, garlic, dairy', 200)}
          {text('Dishes or ingredients you like', 'likes', 'for example dal, paneer', 120)}
          {text('Ingredients you have', 'have', 'for example rice, tomato, chickpea', 200)}
          <label className="field">
            <span>Diet</span>
            <select value={prefs.diet} disabled={saved?.diet === 'vegan'} onChange={e => change({ diet: e.target.value as Diet })}>
              {(['vegetarian', 'vegan', 'non-vegetarian'] as const)
                .filter(d => d !== 'non-vegetarian' || !saved || saved.diet === 'non-vegetarian')
                .map(d => <option key={d} value={d}>{DIET_NAMES[d]}</option>)}
            </select>
          </label>
          <label className="field">
            <span>Cooking time</span>
            <select value={prefs.max_minutes} onChange={e => change({ max_minutes: Number(e.target.value) })}>
              <option value={0}>Any</option>
              <option value={30}>30 minutes or less, waiting included</option>
              <option value={60}>1 hour or less, waiting included</option>
            </select>
          </label>
          {(Object.keys(SLOT_NAMES) as Slot[]).filter(s => prefs.slots.includes(s)).map(slot => (
            <label key={slot} className="field">
              <span>{SLOT_NAMES[slot]} time</span>
              <input type="time" value={prefs.times[slot]} onChange={e => e.target.value && change({ times: { ...prefs.times, [slot]: e.target.value } })} />
            </label>
          ))}
        </div>
        <div className="chips">
          {prefs.diet !== 'vegan' && (!saved || saved.eggs) && <button className={prefs.eggs ? 'chip on' : 'chip'} aria-pressed={prefs.eggs}
            onClick={() => change({ eggs: !prefs.eggs })}>Include egg</button>}
          <button className={prefs.everyday ? 'chip on' : 'chip'} aria-pressed={prefs.everyday}
            onClick={() => change({ everyday: !prefs.everyday })}>Core foods, no occasional choices</button>
          <button className={prefs.make_ahead ? 'chip on' : 'chip'} aria-pressed={prefs.make_ahead}
            onClick={() => change({ make_ahead: !prefs.make_ahead })}>Allow dishes started hours ahead</button>
          <button className={prefs.keto ? 'chip on' : 'chip'} aria-pressed={prefs.keto}
            onClick={() => change({ keto: !prefs.keto })}>Keto day</button>
          <button className="link" onClick={() => { setTyped({ excluded: '', likes: '', have: '' }); setDay(dayFrom(saved)) }}>Reset today's choices</button>
        </div>
        {prefs.everyday && !prefs.keto && <p className="fine">Core foods means vegetables, pulses, whole grains, egg, chicken or fish, with
          no sweetener listed and no deep-frying, and nothing classed as an occasional choice. It does not mean a recipe is healthy.</p>}
        {prefs.keto && <p className="panel panel-caution">A keto day uses only recipes worked out as keto-compatible, and leaves a meal
          empty rather than guessing. It is not a recommendation: a ketogenic diet can be unsafe with some medical conditions and
          medicines and in pregnancy, so it is planned only for a saved adult profile that answered “no” to those.</p>}
        {typed.excluded && <p className="fine">Leaving out is a preference filter, not an allergy check. Recipes with contents that are not
          known (sauces, stock, spice mixes and the like) are left out too.</p>}
      </section>
      )}
      </div>

      <div>
        {!saved?.exclusions.length && !saved?.no_exclusions && !typed.excluded &&
          <p className="tag warn">You haven't told us any foods to leave out, so none are removed. Check every ingredient list.</p>}
        {[...account.conflicts, ...(mode === 'week' ? weekPlan?.notices ?? [] : plan?.notices ?? [])].map(c => <p key={c} className="tag warn">{c}</p>)}
      {error && <Failure message={error} retry={() => last.current && void run(last.current, mode)} />}
      {!(mode === 'week' ? weekPlan : plan) && !error && <Skeleton label="Choosing your meals" />}
      {(mode === 'week' ? weekPlan?.assessment : plan?.assessment) && <EnergyEstimate a={(mode === 'week' ? weekPlan?.assessment : plan?.assessment)!} />}
      {mode === 'day' && plan && (
        <section aria-label="Today's meals" aria-busy={busy}>
          {plan.exclusions.length > 0 && (
            <p className="meta" role="status">
              {plan.exclusions.map(x => x.removed
                ? `“${x.food}”: ${x.removed} recipes left out.`
                : `“${x.food}” matched no recipe, so it has removed nothing. Check the spelling.`).join(' ')}
            </p>
          )}
          {plan.not_used.length > 0 && <p className="meta">Not in any of today's dishes: {plan.not_used.join(', ')}.</p>}
          {plan.day_totals && <DayTotalsBox totals={plan.day_totals} />}
          <div className="actions">
            <button className="btn primary" disabled={busy} onClick={() => void run(request({ keep: {}, variation: day.variation + 1 }), 'day')}>
              <RefreshCw size={16} aria-hidden />Suggest a different day
            </button>
          </div>
          <ol className="plan-list">
            {plan.meals.map(m => <MealCard key={m.slot} meal={m} busy={busy} onSelectMeal={onSelectMeal} onSwap={(slot, to) => void run(request({ swap: slot, to }), 'day')} />)}
          </ol>
        </section>
      )}
      {mode === 'week' && weekPlan && (
        <section aria-label="7-day meal plan" aria-busy={busy}>
          {weekPlan.keto_week && (
            <div className="panel panel-caution">
              <p>
                {weekPlan.keto_week.complete
                  ? 'Complete 7-day ketogenic plan: all 7 days and all meals have verified stated-weight nutrition within the 10% carbohydrate limit.'
                  : `Not a complete 7-day ketogenic plan: ${weekPlan.keto_week.days_complete} of 7 days have all meals verified from stated weights (${weekPlan.keto_week.days_candidate} candidate days from cup/spoon estimates or partial meals). Missing meals stay empty rather than guessing.`}
              </p>
            </div>
          )}
          {weekPlan.exclusions.length > 0 && (
            <p className="meta" role="status">
              {weekPlan.exclusions.map(x => x.removed
                ? `“${x.food}”: ${x.removed} recipes left out.`
                : `“${x.food}” matched no recipe, so it has removed nothing. Check the spelling.`).join(' ')}
            </p>
          )}
          <div className="actions">
            <button className="btn primary" disabled={busy} onClick={() => setDay({ ...day, variation: day.variation + 1 })}>
              <RefreshCw size={16} aria-hidden />Suggest a different week
            </button>
          </div>
          <div className="stack">
            {weekPlan.days.map((d, i) => (
              <section key={i} className="stack" aria-label={`Day ${i + 1}`}>
                <h2>Day {i + 1}</h2>
                {d.day_totals && <DayTotalsBox totals={d.day_totals} />}
                <ol className="plan-list">
                  {d.meals.map(m => <MealCard key={`${i}-${m.slot}`} meal={m} busy={busy} onSelectMeal={onSelectMeal} prefix={`day${i + 1}-`} />)}
                </ol>
              </section>
            ))}
          </div>
        </section>
      )}
      </div>
      </div>
    </>
  )
}
