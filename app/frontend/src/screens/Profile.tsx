import { Heart, Plus, X } from 'lucide-react'
import { useState } from 'react'
import { api, type Account, type Answer, type Diet, type HealthKey, type ProfileInput, type Slot } from '../api'
import { Failure, useLoad } from '../ui'
import { EnergyEstimate } from '../assessment'

type Change = (a: Account, restart: boolean) => void
type ListKey = 'favourite_foods' | 'dislikes' | 'exclusions' | 'pantry'

const NOT_ASKED: Record<HealthKey, Answer> = {
  allergy: 'not_asked', intolerance: 'not_asked', condition: 'not_asked', medication: 'not_asked', pregnancy: 'not_asked',
  diabetes: 'not_asked', kidney: 'not_asked', eating_disorder: 'not_asked',
}
const BLANK: ProfileInput = {
  display_name: '', diet: 'vegetarian', eggs: false, everyday: true, max_minutes: 0, no_exclusions: false, cuisines: [], location: '', regions: [], excluded_cuisines: [],
  age: null, sex: '', height_cm: null, weight_kg: null, target_kg: null, goal: '', activity: '', clinician_kcal: null, keto: false, make_ahead: false, pantry: [], health: NOT_ASKED,
  favourite_foods: [], favourite_dishes: [], dislikes: [], exclusions: [],
  times: { breakfast: '08:00', lunch: '13:00', snack: '17:00', dinner: '20:00' }, slots: ['breakfast', 'lunch', 'snack', 'dinner'],
}
const SLOT_NAMES: Record<Slot, string> = { breakfast: 'Breakfast', lunch: 'Lunch', snack: 'Snack', dinner: 'Dinner' }
export const DIET_NAMES: Record<Diet, string> = { vegetarian: 'Vegetarian', vegan: 'Vegan by ingredient names', 'non-vegetarian': 'Non-vegetarian' }
const ANSWERS: Record<Answer, string> = { not_asked: 'Not answered', yes: 'Yes', no: 'No', unknown: 'I don’t know' }
const QUESTIONS: Record<HealthKey, string> = {
  allergy: 'Any food allergy?', intolerance: 'Any food intolerance?', condition: 'Any diagnosed medical condition?',
  medication: 'Taking any medicines?', pregnancy: 'Pregnant or breastfeeding?',
  diabetes: 'Do you have diabetes?', kidney: 'Any kidney disease?', eating_disorder: 'An eating disorder, now or in the past?',
}
const GOAL_NAMES = { loss: 'Lose weight', gain: 'Gain weight', maintain: 'Keep my weight' }
const ACTIVITY_NAMES = {
  sedentary: 'Mostly sitting, little exercise', light: 'Light exercise 1 to 3 days a week', moderate: 'Moderate exercise 3 to 5 days a week',
  active: 'Hard exercise 6 to 7 days a week', very_active: 'Very hard exercise or a physical job',
}
const STEPS = ['About you', 'Food', 'Daily life']
const input = (a: Account): ProfileInput => a.profile ? { ...a.profile, favourite_dishes: a.profile.favourite_dishes.map(d => d.id) } : BLANK

function Words({ label, value, onChange }: { label: string; value: string[]; onChange: (v: string[]) => void }) {
  const [draft, setDraft] = useState('')
  const add = () => {
    const w = draft.trim().replace(/\s+/g, ' ')
    if (w && !value.some(v => v.toLowerCase() === w.toLowerCase()) && value.length < 12) onChange([...value, w])
    setDraft('')
  }
  return (
    <div>
      <div className="chips">{value.map(v => <button type="button" key={v} className="chip on" aria-label={`Remove ${v}`} onClick={() => onChange(value.filter(x => x !== v))}>{v} <X size={12} aria-hidden /></button>)}</div>
      <div className="btn-row">
        <input type="text" maxLength={40} value={draft} aria-label={label} placeholder="Add a region" onChange={e => setDraft(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); add() } }} />
        <button type="button" className="btn secondary small" onClick={add}><Plus size={14} aria-hidden />Add</button>
      </div>
    </div>
  )
}

export function Favourite({ id, account, onAccount }: { id: string; account: Account; onAccount: Change }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const current = input(account)
  const on = current.favourite_dishes.includes(id)
  const toggle = async () => {
    setBusy(true); setError('')
    try {
      onAccount(await api.saveProfile({ ...current, favourite_dishes: on ? current.favourite_dishes.filter(x => x !== id) : [...current.favourite_dishes, id] }), false)
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  return (
    <>
      <div className="actions">
        <button className={on ? 'chip on' : 'chip'} aria-pressed={on} disabled={busy} onClick={() => void toggle()}>
          <Heart size={16} aria-hidden />{on ? 'Saved as a favourite' : 'Save to favourites'}
        </button>
      </div>
      {!account.profile && <p className="fine">Saving this creates a profile kept for this browser. <a href="#/profile">What is saved</a></p>}
      {error && <Failure message={error} />}
    </>
  )
}

function Foods({ title, help, values, draft, setDraft, set }: {
  title: string; help: string; values: string[]; draft: string; setDraft: (v: string) => void; set: (v: string[]) => void
}) {
  const add = () => { if (draft.trim()) { set([...values, ...draft.split(',').map(x => x.trim().toLowerCase()).filter(x => x && !values.includes(x))]); setDraft('') } }
  return (
    <div>
      <div className="tags-input">
        <label className="field">
          <span>{title}</span>
          <input type="text" maxLength={60} value={draft} onChange={e => setDraft(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); add() } }} />
        </label>
        <button type="button" className="btn secondary" aria-label={`Add to ${title.toLowerCase()}`} onClick={add}><Plus size={18} aria-hidden />Add</button>
      </div>
      <p className="fine">{help}</p>
      <div className="chips">
        {values.map(v => <button type="button" key={v} className="chip" aria-label={`Remove ${v} from ${title.toLowerCase()}`}
          onClick={() => set(values.filter(x => x !== v))}>{v}<X size={14} aria-hidden /></button>)}
      </div>
    </div>
  )
}

function Dishes({ chosen, titles, diet, set }: { chosen: string[]; titles: Record<string, string>; diet: string; set: (ids: string[], id?: string, title?: string) => void }) {
  const [q, setQ] = useState('')
  const found = useLoad(() => q.trim().length < 3 ? Promise.resolve(null) : api.library({
    q, cuisine: '', meal: '', diet, tag: '', exclude: '', photo_only: false, quick: false, everyday: false, nutrition: false, page: 1,
    quality: '', highlight: '', keto: '',
  }), `${diet} ${q}`)
  return (
    <div>
      <label className="field">
        <span>Find a favourite dish</span>
        <input type="search" maxLength={80} value={q} onChange={e => setQ(e.target.value)} />
      </label>
      {found.error && <Failure message={found.error} retry={found.retry} />}
      {found.data && (
        <div className="chips" aria-label="Matching dishes">
          {found.data.recipes.filter(r => !chosen.includes(r.id)).slice(0, 6).map(r => (
            <button type="button" key={r.id} className="chip" onClick={() => { set([...chosen, r.id], r.id, r.title); setQ('') }}>
              <Plus size={14} aria-hidden />{r.title}
            </button>
          ))}
          {found.data.total === 0 && <p className="fine">No recipe matches.</p>}
        </div>
      )}
      <p className="fine">Your favourite dishes:{chosen.length === 0 && ' none yet.'}</p>
      <div className="chips">
        {chosen.map(id => <button type="button" key={id} className="chip on" aria-label={`Remove ${titles[id] ?? id} from favourite dishes`}
          onClick={() => set(chosen.filter(x => x !== id))}>{titles[id] ?? id}<X size={14} aria-hidden /></button>)}
      </div>
    </div>
  )
}

export default function Profile({ account, onAccount }: { account: Account; onAccount: Change }) {
  const options = useLoad(api.libraryOptions, 'library-options')
  const [form, setForm] = useState(() => input(account))
  const [drafts, setDrafts] = useState<Record<ListKey, string>>({ favourite_foods: '', dislikes: '', exclusions: '', pantry: '' })
  const [step, setStep] = useState(0)
  const [titles, setTitles] = useState<Record<string, string>>(() => Object.fromEntries((account.profile?.favourite_dishes ?? []).map(d => [d.id, d.title])))
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const saved = account.profile
  const unsaved = JSON.stringify(form) !== JSON.stringify(input(account)) || Object.values(drafts).some(d => d.trim())

  const change = (part: Partial<ProfileInput>) => { setForm({ ...form, ...part }); setStatus('') }
  const foods = (key: ListKey, title: string, help: string) => (
    <Foods title={title} help={help} values={form[key]} draft={drafts[key]}
      setDraft={v => { setDrafts({ ...drafts, [key]: v }); setStatus('') }} set={v => change({ [key]: v })} />
  )

  const send = async (next: ProfileInput, message: string) => {
    setBusy(true); setError(''); setStatus('')
    try {
      const result = await api.saveProfile(next)
      setForm(input(result))
      setDrafts({ favourite_foods: '', dislikes: '', exclusions: '', pantry: '' })
      onAccount(result, true)
      setStatus(message)
      setBusy(false)
      return true
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
    return false
  }
  // Anything typed but not yet added is saved too, so a restriction is never lost by forgetting "Add".
  const save = () => {
    const next = { ...form }
    for (const key of Object.keys(drafts) as ListKey[])
      if (drafts[key].trim()) next[key] = [...next[key], ...drafts[key].split(',')]
    // A first profile ends the setup: go on to the day of meals it shapes.
    void send(next, saved ? 'Changes saved.' : 'Profile saved.').then(ok => { if (ok && guided) location.hash = '#/plan' })
  }
  const remove = async () => {
    setBusy(true); setError('')
    try {
      const result = await api.deleteProfile()
      setForm(BLANK); setTitles({}); setConfirming(false); setStep(0)
      onAccount(result, true)
      setStatus('Your saved profile has been deleted.')
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }

  // A first profile is filled in a few steps at a time, and can be saved at any of them. A saved one shows everything.
  const guided = !saved && !account.missing
  const show = (n: number) => !guided || step === n
  const go = (n: number) => { setStep(n); window.scrollTo({ top: 0, behavior: 'instant' }) }
  const question = (key: HealthKey) => (
    <label key={key} className="field"><span>{QUESTIONS[key]}</span>
      <select value={form.health[key]} onChange={e => change({ health: { ...form.health, [key]: e.target.value as Answer } })}>
        {(Object.keys(ANSWERS) as Answer[]).map(a => <option key={a} value={a}>{ANSWERS[a]}</option>)}
      </select></label>
  )
  const number = (key: 'age' | 'height_cm' | 'weight_kg' | 'target_kg' | 'clinician_kcal', label: string, min: number, max: number) => (
    <label className="field"><span>{label}</span>
      <input type="number" inputMode="decimal" min={min} max={max} step={key === 'age' || key === 'clinician_kcal' ? 1 : 0.1} value={form[key] ?? ''}
        autoComplete="off" onChange={e => change({ [key]: e.target.value === '' ? null : Number(e.target.value) })} /></label>
  )
  const choice = <K extends 'sex' | 'goal' | 'activity'>(key: K, label: string, names: Record<string, string>) => (
    <label className="field"><span>{label}</span>
      <select value={form[key]} onChange={e => change({ [key]: e.target.value as ProfileInput[K] })}>
        <option value="">Not answered</option>
        {Object.entries(names).map(([v, text]) => <option key={v} value={v}>{text}</option>)}
      </select></label>
  )

  return (
    <>
      <header className="page-head">
        <p className="eyebrow">Profile and preferences</p>
        <h1>Your food profile</h1>
        <p className="lede">Saved choices are applied to every day of meals and every swap.</p>
        <p className="fine">
          Kept on the computer that runs this demonstration, unencrypted, and linked to this browser by a cookie. Anyone using
          this browser can see and change it, and there is no sign-in. This is a demonstration: use made-up details, not your
          real health or body information. Everything is optional.
        </p>
      </header>

      {account.missing && <Failure message="Your saved profile couldn't be found. Check your choices and save them again." />}

      <div className="profile-layout">
      <div className="jump" aria-label={guided ? 'Setup steps' : 'Profile sections'} role="group">
        {guided
          ? STEPS.map((label, n) => <button key={label} type="button" aria-current={step === n ? 'step' : undefined} onClick={() => go(n)}>{n + 1}. {label}</button>)
          : [['you', 'You'], ['health', 'Health'], ['keto-days', 'Keto days'], ['strict', 'Never include'], ['likes', 'Likes and dislikes'], ['cuisines', 'Cuisines'], ['schedule', 'Daily life']].map(([id, label]) => (
            <button key={id} type="button" onClick={() => document.getElementById(id)?.closest('section')?.scrollIntoView({ block: 'start' })}>{label}</button>
          ))}
      </div>
      <div className="stack">
      {saved && (
        <section className="card" aria-labelledby="overview">
          <h2 id="overview">Overview{saved.display_name && `: ${saved.display_name}`}</h2>
          <dl className="facts">
            <div><dt>Food pattern</dt><dd>{DIET_NAMES[saved.diet]}{saved.diet !== 'vegan' && (saved.eggs ? ', egg included' : ', no egg')}</dd></div>
            <div><dt>Age</dt><dd>{saved.age ?? 'Not told'}</dd></div>
            <div><dt>Height and weight</dt><dd>{saved.height_cm ? `${saved.height_cm} cm` : 'Not told'}, {saved.weight_kg ? `${saved.weight_kg} kg` : 'Not told'}</dd></div>
            <div><dt>Weight goal</dt><dd>{saved.goal ? GOAL_NAMES[saved.goal] : 'Not told'}{saved.target_kg && saved.goal !== 'maintain' ? `, to ${saved.target_kg} kg` : ''}</dd></div>
            <div><dt>Keto days</dt><dd>{saved.keto ? 'Asked for' : 'No'}</dd></div>
            <div><dt>Food allergy</dt><dd>{ANSWERS[saved.health.allergy]}</dd></div>
            <div><dt>Never include (strict)</dt><dd>{saved.exclusions.join(', ') || (saved.no_exclusions ? 'Nothing, as you told us' : 'Not told')}</dd></div>
            <div><dt>Dislikes (avoided)</dt><dd>{saved.dislikes.join(', ') || 'None'}</dd></div>
            <div><dt>Favourites (preferred)</dt><dd>{[...saved.favourite_foods, ...saved.favourite_dishes.map(d => d.title)].join(', ') || 'None'}</dd></div>
            <div><dt>Location</dt><dd>{saved.location || 'Not told'}</dd></div>
            <div><dt>Cuisines (preferred)</dt><dd>{[...saved.cuisines, ...saved.regions].join(', ') || 'Any'}</dd></div>
            <div><dt>Cuisines (left out)</dt><dd>{saved.excluded_cuisines.join(', ') || 'None'}</dd></div>
            <div><dt>Meals</dt><dd>{saved.slots.map(s => `${SLOT_NAMES[s]} ${saved.times[s]}`).join(', ')}</dd></div>
          </dl>
          {[...account.conflicts, ...account.notices].map(c => <p key={c} className="tag warn">{c}</p>)}
        </section>
      )}

      {saved && account.assessment && <EnergyEstimate a={account.assessment} />}

      <form className="stack" onSubmit={e => { e.preventDefault(); save() }}>
        {show(0) && <section className="card" aria-labelledby="you">
          <h2 id="you">You</h2>
          <div className="filter-grid">
            <label className="field wide"><span>Display name (optional)</span>
              <input type="text" maxLength={40} value={form.display_name} autoComplete="off" onChange={e => change({ display_name: e.target.value })} /></label>
            {number('age', 'Age in years', 18, 120)}
            {choice('sex', 'Sex used by the energy equation', { female: 'Female', male: 'Male' })}
            {number('height_cm', 'Height in cm', 120, 230)}
            {number('weight_kg', 'Current weight in kg', 30, 300)}
            {choice('goal', 'Weight goal', GOAL_NAMES)}
            {(form.goal === 'loss' || form.goal === 'gain') && number('target_kg', 'Target weight in kg', 30, 300)}
            {choice('activity', 'Activity level', ACTIVITY_NAMES)}
            {number('clinician_kcal', 'Daily kcal from your clinician (only if given one)', 1000, 4500)}
          </div>
          <p className="fine">Age, sex, height, weight and activity are what the energy equation needs. Without sex a range is shown.
            The goal and target decide whether anything is added or taken off. All are optional: meals are still suggested without them.</p>
        </section>}

        {show(0) && <section className="card" aria-labelledby="health">
          <h2 id="health">Health questions</h2>
          <p className="fine">Asked for safety only. These decide whether a calorie figure or a keto day is appropriate, and whether
            general diabetes food guidance is shown. NutriVanta gives no advice about medicines.</p>
          <div className="filter-grid">
            {(['diabetes', 'kidney', 'eating_disorder', 'condition', 'medication', 'pregnancy'] as const)
              .filter(k => k !== 'pregnancy' || form.sex !== 'male').map(question)}
          </div>
        </section>}

        {show(1) && <><section className="card" aria-labelledby="pattern">
          <h2 id="pattern">Food pattern and allergies</h2>
          <div className="filter-grid">
            <label className="field"><span>Food pattern</span>
              <select value={form.diet} onChange={e => change({ diet: e.target.value as Diet, eggs: e.target.value === 'vegan' ? false : form.eggs })}>
                {Object.entries(DIET_NAMES).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
              </select></label>
            {question('allergy')}
            {question('intolerance')}
          </div>
          <label className="check">
            <input type="checkbox" checked={form.eggs} disabled={form.diet === 'vegan'} onChange={e => change({ eggs: e.target.checked })} />
            I eat egg
          </label>
          {(form.health.allergy === 'yes' || form.health.intolerance === 'yes') &&
            <p className="tag warn">Add those foods below. No meals are planned until at least one is listed, and leaving foods out is not an allergy check.</p>}
        </section>

        <section className="card" aria-labelledby="keto-days">
          <h2 id="keto-days">Keto days</h2>
          <label className="check">
            <input type="checkbox" checked={form.keto} onChange={e => change({ keto: e.target.checked })} />
            Plan my days with keto-compatible recipes only
          </label>
          <p className="fine">Not a recommendation. A ketogenic diet can be unsafe with some medical conditions and medicines and in
            pregnancy or breastfeeding, so a keto day is planned only with an age given and “No” to each health question.</p>
        </section>

        <section className="card" aria-labelledby="strict">
          <h2 id="strict">Never include (strict)</h2>
          {foods('exclusions', 'Foods to leave out', 'A recipe naming one is never suggested, and neither is one with unstated contents. This is not an allergy check.')}
          <label className="check">
            <input type="checkbox" checked={form.no_exclusions && !form.exclusions.length} disabled={form.exclusions.length > 0}
              onChange={e => change({ no_exclusions: e.target.checked })} />
            I have nothing to leave out
          </label>
          <p className="fine">Words such as meat, fish, seafood, egg, dairy, gluten or nuts leave out the whole group.</p>
        </section>

        <section className="card" aria-labelledby="likes">
          <h2 id="likes">Likes and dislikes</h2>
          <div className="stack">
            {foods('dislikes', 'Dislikes', 'Avoided where another dish fits.')}
            {foods('favourite_foods', 'Favourite foods', 'Recipes naming them are chosen more often.')}
            <Dishes chosen={form.favourite_dishes} titles={titles}
              diet={form.diet === 'non-vegetarian' ? (form.eggs ? 'non-vegetarian' : '') : form.diet === 'vegan' ? 'vegan' : form.eggs ? 'eggs' : ''}
              set={(ids, id, title) => { change({ favourite_dishes: ids }); if (id && title) setTitles({ ...titles, [id]: title }) }} />
          </div>
        </section>

        <section className="card" aria-labelledby="cuisines">
          <h2 id="cuisines">Where you live and what you like to eat</h2>
          <p className="fine">Your location and your cuisine choices are separate. Living in a place does not mean you want its food.</p>
          <label>Location (city and state, optional)
            <input type="text" maxLength={60} value={form.location} autoComplete="off" onChange={e => change({ location: e.target.value })} /></label>
          <h3>Preferred cuisines</h3>
          <p className="fine">Chosen more often. Choosing an Indian cuisine keeps the plan to Indian dishes.</p>
          {options.error && <Failure message={options.error} retry={options.retry} />}
          <div className="chips">
            {options.data?.cuisines.map(c => {
              const on = form.cuisines.includes(c.name)
              return <button type="button" key={c.name} className={on ? 'chip on' : 'chip'} aria-pressed={on} disabled={!on && form.cuisines.length >= 12}
                onClick={() => change({ cuisines: on ? form.cuisines.filter(x => x !== c.name) : [...form.cuisines, c.name], excluded_cuisines: form.excluded_cuisines.filter(x => x !== c.name) })}>{c.name}</button>
            })}
          </div>
          <h3>Regional cuisines in your own words</h3>
          <p className="fine">For example Bhopali or Malwa. A region is matched only to a cuisine label that really exists in the recipe library; otherwise it is saved and the plan says it could not be matched.</p>
          <Words label="Regions" value={form.regions} onChange={regions => change({ regions })} />
          <h3>Cuisines to leave out</h3>
          <p className="fine">Dishes with one of these labels are not planned. Excluding South Indian also leaves out Tamil, Kerala, Andhra, Karnataka and Hyderabadi.</p>
          <div className="chips">
            {options.data?.cuisines.map(c => {
              const on = form.excluded_cuisines.includes(c.name)
              return <button type="button" key={`x-${c.name}`} className={on ? 'chip on' : 'chip'} aria-pressed={on} disabled={!on && form.excluded_cuisines.length >= 12}
                onClick={() => change({ excluded_cuisines: on ? form.excluded_cuisines.filter(x => x !== c.name) : [...form.excluded_cuisines, c.name], cuisines: form.cuisines.filter(x => x !== c.name) })}>{on ? 'Not ' : ''}{c.name}</button>
            })}
          </div>
        </section>

        </>}

        {show(2) && <section className="card" aria-labelledby="schedule">
          <h2 id="schedule">Daily life and eating schedule</h2>
          {(Object.keys(SLOT_NAMES) as Slot[]).map(slot => {
            const on = form.slots.includes(slot)
            return (
              <div key={slot} className="schedule">
                <label className="check">
                  <input type="checkbox" checked={on} disabled={on && form.slots.length === 1}
                    onChange={() => change({ slots: on ? form.slots.filter(s => s !== slot) : [...form.slots, slot] })} />
                  {SLOT_NAMES[slot]}
                </label>
                <input type="time" aria-label={`${SLOT_NAMES[slot]} time`} value={form.times[slot]} disabled={!on}
                  onChange={e => e.target.value && change({ times: { ...form.times, [slot]: e.target.value } })} />
              </div>
            )
          })}
          <div className="filter-grid">
            <label className="field"><span>Cooking time</span>
              <select value={form.max_minutes} onChange={e => change({ max_minutes: Number(e.target.value) })}>
                <option value={0}>Any</option>
                <option value={30}>30 minutes or less, waiting included</option>
                <option value={60}>1 hour or less, waiting included</option>
              </select></label>
          </div>
          <label className="check">
            <input type="checkbox" checked={form.everyday} onChange={e => change({ everyday: e.target.checked })} />
            Core foods, no occasional choices (no listed sweetener or deep-frying)
          </label>
          <label className="check">
            <input type="checkbox" checked={form.make_ahead} onChange={e => change({ make_ahead: e.target.checked })} />
            I can start dishes hours ahead (soaking, marinating, setting)
          </label>
          {foods('pantry', 'Foods you usually have', 'Recipes naming them are chosen more often. Food budget is not asked: there is no reliable price data.')}
        </section>}

        {error && <Failure message={error} />}
        <div className={unsaved ? 'save-bar pending' : 'save-bar'}>
          {guided && step > 0 && <button type="button" className="btn secondary" onClick={() => go(step - 1)}>Back</button>}
          {guided && step < STEPS.length - 1 && <button type="button" className="btn secondary" onClick={() => go(step + 1)}>Next</button>}
          <button type="submit" className="btn primary" disabled={busy}>{guided ? 'Save and see my meals' : 'Save profile'}</button>
          {!guided && <a className="btn secondary" href="#/plan">Go to your meals</a>}
          <p role="status" className="meta">{status || (unsaved ? 'You have changes that are not saved.' : '')}</p>
        </div>
      </form>

      {saved && (
        <section className="card" aria-labelledby="reset">
          <h2 id="reset">Reset or delete</h2>
          <div className="actions">
            <button className="btn secondary" disabled={busy} onClick={() => { setTitles({}); void send({ ...BLANK, display_name: saved.display_name }, 'Preferences reset. Your name is kept.') }}>Reset preferences</button>
            {!confirming
              ? <button className="btn secondary" disabled={busy} onClick={() => setConfirming(true)}>Delete my profile</button>
              : <>
                  <button className="btn primary" disabled={busy} onClick={() => void remove()}>Yes, delete everything saved</button>
                  <button className="btn secondary" onClick={() => setConfirming(false)}>Keep it</button>
                </>}
          </div>
          <p className="fine">Reset removes your choices and personal details, including what you never include.</p>
        </section>
      )}
      </div>
      </div>
    </>
  )
}
