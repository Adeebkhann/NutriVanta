import { CalendarDays, MessageCircle, Sparkles, TrendingUp, UserRound } from 'lucide-react'
import { useEffect } from 'react'
import { dietitianApi, type DietitianState, type Meal } from '../api'
import { Failure, Skeleton, Thumb, useLoad } from '../ui'

const greeting = () => { const h = new Date().getHours(); return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening' }
const SLOT_ORDER = ['breakfast', 'lunch', 'snack', 'dinner']

function NutritionChip({ meal }: { meal: Meal }) {
  const r = meal.recipe!
  if (meal.portion && meal.portion.energy != null) return <span className="state ok">✓ {Math.round(meal.portion.energy)} kcal · calculated</span>
  if (r.at_least?.energy != null) return <span className="state part">◐ at least {Math.round(r.at_least.energy)} kcal per serving · partial</span>
  return <span className="state unk">? Nutrition not calculable</span>
}

function TodayMeal({ meal }: { meal: Meal }) {
  const r = meal.recipe
  if (!r) return (
    <li className="today-meal empty"><div className="thumb" aria-hidden>–</div>
      <div><p className="slot">{meal.label} · {meal.time}</p><h3>No {meal.label.toLowerCase()} suggestion</h3><p className="meta">{meal.note ?? 'Nothing in the library fits your choices here.'}</p></div></li>
  )
  return (
    <li className="today-meal">
      <Thumb title={r.title} photo={r.photo} />
      <div>
        <p className="slot">{meal.label} · {meal.time}</p>
        <h3><a href={`#/dish/${r.id}`}>{r.title.replace(/ \(First-Party Keto Specification\)/, '')}</a></h3>
        <p className="meta">{[...r.cuisines, r.time_text].filter(Boolean).join(' · ') || 'Details not stated'}</p>
        <NutritionChip meal={meal} />
        {r.original_spec && <p className="fine">Original NutriVanta specification, not kitchen-tested.</p>}
      </div>
    </li>
  )
}

function Body({ state }: { state: DietitianState }) {
  const p = state.profile_summary
  const plan = state.plan_approved ?? state.plan_draft
  const dayIndex = Math.min(state.today_index ?? 0, (plan?.days.length ?? 1) - 1)
  const today = plan?.days[dayIndex]
  const meals = [...(today?.meals ?? [])].sort((a, b) => SLOT_ORDER.indexOf(a.slot) - SLOT_ORDER.indexOf(b.slot))
  const n = plan?.summary.nutrition
  const planned = plan?.summary.meals_planned ?? 0
  const target = state.assessment.energy_target
  const prog = state.progress

  // One honest nudge for the assistant: a meal today whose nutrition cannot be worked out.
  const weak = meals.find(m => m.recipe && !(m.portion && m.portion.energy != null))
  useEffect(() => {
    if (weak?.recipe) window.dispatchEvent(new CustomEvent('nv-nudge', { detail: `I can't fully work out the calories for your ${weak.label.toLowerCase()}. Want a swap?` }))
  }, [weak?.recipe?.id])

  return (
    <>
      <header className="dash-head">
        <div>
          <p className="eyebrow">{new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}</p>
          <h1>{greeting()}{p.name ? `, ${p.name}` : ''}</h1>
          <p className="lede">{plan ? `Day ${dayIndex + 1} of your ${plan.status === 'approved' ? 'approved' : 'draft'} plan.` : 'Your plan starts from your profile.'}</p>
        </div>
        <div className="actions">
          <a className="btn primary" href={plan ? '#/plan' : p.has_profile ? '#/dietitian' : '#/profile'}>
            <CalendarDays size={18} aria-hidden />{plan ? 'Open My Diet Plan' : p.has_profile ? 'Draft my 7-day plan' : 'Set up My Profile'}</a>
          <button type="button" className="btn secondary" onClick={() => window.dispatchEvent(new Event('nv-open-assistant'))}><MessageCircle size={18} aria-hidden />Ask the Dietitian</button>
        </div>
      </header>

      <section className="stat-grid" aria-label="At a glance">
        <div className="stat"><span>Daily energy estimate</span><strong>{target ? `About ${target.toLocaleString('en-IN')} kcal` : 'Not estimated'}</strong>
          <small>{target ? 'An estimate, not advice.' : 'Add your details in My Profile.'}</small></div>
        <div className="stat"><span>Your plan</span><strong>{plan ? (plan.status === 'approved' ? 'Approved' : 'Draft') : 'None yet'}</strong>
          <small>{plan ? `${plan.summary.distinct} different dishes this week` : 'Ask the Dietitian to draft one.'}</small></div>
        <div className="stat"><span>Nutrition known</span><strong>{n ? `${n.complete} of ${planned} meals` : '–'}</strong>
          <small>{n ? (n.target_validated ? 'Week checked against your estimate.' : 'Not checked against your target: some meals can’t be calculated.') : 'Appears once a plan exists.'}</small></div>
        <div className="stat"><span>Meals recorded</span><strong>{prog.recorded}</strong>
          <small>{prog.adherence ? `${prog.adherence.eaten} of ${prog.adherence.of} eaten as planned` : 'Record meals in My Progress.'}</small></div>
      </section>

      <div className="dash-grid">
        <section className="card" aria-label="Today's meals">
          <div className="section-head"><h2>Today’s meals</h2>{plan && <a href="#/plan">See the whole week</a>}</div>
          {!p.has_profile && <p>No profile yet. <a href="#/profile">Set up My Profile</a> so the Dietitian can estimate your needs and plan your week.</p>}
          {p.has_profile && !plan && <p>No plan yet. Ask the Dietitian to draft your first 7 days; you review it before anything is final.</p>}
          {meals.length > 0 && <ul className="today-list">{meals.map(m => <TodayMeal key={m.slot} meal={m} />)}</ul>}
        </section>

        <div className="stack">
          <section className="card" aria-label="Week completeness">
            <h2>This week’s nutrition</h2>
            {n && planned > 0 ? <>
              <div className="meter" role="img" aria-label={`${n.complete} calculated, ${n.lower_bound} partial, ${n.unknown} not calculable, of ${planned} meals`}>
                <i className="ok" style={{ flex: n.complete }} /><i className="part" style={{ flex: n.lower_bound }} /><i className="unk" style={{ flex: n.unknown }} />
              </div>
              <ul className="legend"><li><i className="ok" />{n.complete} calculated</li><li><i className="part" />{n.lower_bound} partial (at least)</li><li><i className="unk" />{n.unknown} not calculable</li></ul>
              {plan?.summary.limits?.map(l => <p key={l} className="fine">{l}</p>)}
            </> : <p className="fine">Once you have a plan, this shows how many of its meals have nutrition that can be worked out. Missing figures are never counted as zero.</p>}
          </section>
          <section className="card" aria-label="Shortcuts">
            <h2>Shortcuts</h2>
            <ul className="shortcuts">
              <li><a href="#/progress"><TrendingUp size={18} aria-hidden />My Progress</a></li>
              <li><a href="#/explore"><Sparkles size={18} aria-hidden />Browse recipes</a></li>
              <li><a href="#/profile"><UserRound size={18} aria-hidden />Edit my profile</a></li>
            </ul>
          </section>
        </div>
      </div>
    </>
  )
}

export default function Dashboard() {
  const { data, error, retry } = useLoad(dietitianApi.state, 'dashboard')
  return (
    <section className="page-shell dashboard">
      {error ? <Failure message={error} retry={retry} /> : data ? <Body state={data} /> : <Skeleton label="Opening your dashboard" cards={3} />}
    </section>
  )
}
