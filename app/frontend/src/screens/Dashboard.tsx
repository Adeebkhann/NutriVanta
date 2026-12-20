import { motion, useReducedMotion } from 'motion/react'
import { Apple, ArrowRight, CalendarDays, ChevronRight, ClipboardList, MessageCircle, Sparkles, TrendingUp, UserRound, Utensils, Zap } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, dietitianApi, type Card, type DietitianState, type Meal } from '../api'
import { Failure, Skeleton, tint, useLoad } from '../ui'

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
    <li className="dx-meal empty"><div className="dx-meal-photo ph" aria-hidden>–</div>
      <div className="dx-meal-body"><p className="slot">{meal.label} · {meal.time}</p><h3>No {meal.label.toLowerCase()} suggestion</h3><p className="meta">{meal.note ?? 'Nothing in the library fits your choices here.'}</p></div></li>
  )
  return (
    <li className="dx-meal">
      <a className="dx-meal-photo" href={`#/dish/${r.id}`} tabIndex={-1} aria-hidden>
        {r.photo ? <img src={r.photo.url} alt="" loading="lazy" /> : <span className="ph" style={{ background: tint(r.title) }}>{r.title.trim()[0]?.toUpperCase()}</span>}
      </a>
      <div className="dx-meal-body">
        <p className="slot">{meal.label} · {meal.time}</p>
        <h3><a href={`#/dish/${r.id}`}>{r.title.replace(/ \(First-Party Keto Specification\)/, '')}</a></h3>
        <p className="meta">{[...r.cuisines, r.time_text].filter(Boolean).join(' · ') || 'Details not stated'}</p>
        <NutritionChip meal={meal} />
        {r.original_spec && <p className="fine">Original NutriVanta specification, not kitchen-tested.</p>}
      </div>
    </li>
  )
}

/* A number that counts up once when it appears; shown at once when motion is reduced. */
function Count({ to }: { to: number }) {
  const still = useReducedMotion()
  const [v, setV] = useState(still ? to : 0)
  useEffect(() => {
    if (still) { setV(to); return }
    let raf = 0
    const t0 = performance.now()
    const tick = (t: number) => {
      const k = Math.min(1, (t - t0) / 900)
      setV(Math.round(to * (1 - Math.pow(1 - k, 3))))
      if (k < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [to, still])
  return <>{v.toLocaleString('en-IN')}</>
}

const Leaf = ({ className, style }: { className: string; style?: React.CSSProperties }) => (
  <svg className={className} style={style} viewBox="0 0 64 64" aria-hidden><path d="M4 60C4 28 24 6 60 4c0 34-20 56-56 56Z" /><path className="vein" d="M8 56C24 40 38 26 54 10" /></svg>
)

/* Real photographs from the licensed recipe library, used as scenery. They are not the person's plan. */
function useDishes() {
  const found = useLoad(() => api.featured(), 'dashboard-dishes')
  return (found.data?.recipes ?? []).filter((r): r is Card & { photo: NonNullable<Card['photo']> } => !!r.photo)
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
  const dishes = useDishes()
  const still = useReducedMotion()
  const hero = dishes.slice(0, 3)
  const spare = dishes.slice(3, 6)
  const banner = dishes[3] ?? dishes[0]

  // One honest nudge for the assistant: a meal today whose nutrition cannot be worked out.
  const weak = meals.find(m => m.recipe && !(m.portion && m.portion.energy != null))
  useEffect(() => {
    if (weak?.recipe) window.dispatchEvent(new CustomEvent('nv-nudge', { detail: `I can't fully work out the calories for your ${weak.label.toLowerCase()}. Want a swap?` }))
  }, [weak?.recipe?.id])

  const rise = { hidden: { opacity: 0, y: 18 }, show: { opacity: 1, y: 0, transition: { duration: .55, ease: [.22, .7, .2, 1] as [number, number, number, number] } } }
  const list = { hidden: {}, show: { transition: { staggerChildren: still ? 0 : .09, delayChildren: .1 } } }
  const credits = [...hero, ...(banner && !hero.includes(banner) ? [banner] : [])]

  return (
    <motion.div className="dx" variants={list} initial={still ? false : 'hidden'} animate="show">
      <motion.header className="dx-hero" variants={rise}>
        <Leaf className="dx-leaf l1" /><Leaf className="dx-leaf l2" /><Leaf className="dx-leaf l3" />
        <div className="dx-copy">
          <p className="eyebrow">{new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}</p>
          <h1>{greeting()}{p.name ? `, ${p.name}` : ''}<svg className="dx-spark" viewBox="0 0 40 40" aria-hidden><path d="M6 30 16 20M16 8l2 10M30 12 22 20" /></svg></h1>
          <p className="lede">{plan ? `Day ${dayIndex + 1} of your ${plan.status === 'approved' ? 'approved' : 'draft'} plan.` : 'Your plan starts from your profile.'}</p>
          <div className="actions">
            <a className="btn primary" href={plan ? '#/plan' : p.has_profile ? '#/dietitian' : '#/profile'}>
              <CalendarDays size={18} aria-hidden />{plan ? 'Open My Diet Plan' : p.has_profile ? 'Draft my 7-day plan' : 'Set up My Profile'}</a>
            <button type="button" className="btn secondary" onClick={() => window.dispatchEvent(new Event('nv-open-assistant'))}><MessageCircle size={18} aria-hidden />Ask the Dietitian</button>
          </div>
        </div>
        {hero.length > 0 && <div className="dx-plates">
          <i className="dx-ring r1" aria-hidden /><i className="dx-ring r2" aria-hidden />
          {hero.map((d, i) => <a key={d.id} className={`dx-plate p${i + 1}`} href={`#/dish/${d.id}`} aria-label={d.title.replace(/ \(First-Party Keto Specification\)/, '')}>
            <img src={d.photo.url} alt="" /></a>)}
        </div>}
      </motion.header>

      <motion.section className="dx-stats" aria-label="At a glance" variants={list}>
        <motion.a className="dx-stat" href={p.has_profile ? '#/dietitian' : '#/profile'} variants={rise}><span className="dx-ico"><Zap size={22} aria-hidden /></span>
          <div><span>Daily energy estimate</span><strong>{target ? <>About <Count to={target} /> kcal</> : 'Not estimated'}</strong>
            <small>{target ? 'An estimate, not advice.' : 'Add your details in My Profile.'}</small></div><ChevronRight className="dx-go" size={18} aria-hidden /></motion.a>
        <motion.a className="dx-stat" href={plan ? '#/plan' : '#/dietitian'} variants={rise}><span className="dx-ico"><ClipboardList size={22} aria-hidden /></span>
          <div><span>Your plan</span><strong>{plan ? (plan.status === 'approved' ? 'Approved' : 'Draft') : 'None yet'}</strong>
            <small>{plan ? `${plan.summary.distinct} different dishes this week` : 'Ask the Dietitian to draft one.'}</small></div><ChevronRight className="dx-go" size={18} aria-hidden /></motion.a>
        <motion.a className="dx-stat" href="#/plan" variants={rise}><span className="dx-ico"><Apple size={22} aria-hidden /></span>
          <div><span>Nutrition known</span><strong>{n ? <><Count to={n.complete} /> of {planned} meals</> : '–'}</strong>
            <small>{n ? (n.target_validated ? 'Week checked against your estimate.' : 'Not checked against your target: some meals can’t be calculated.') : 'Appears once a plan exists.'}</small></div><ChevronRight className="dx-go" size={18} aria-hidden /></motion.a>
        <motion.a className="dx-stat" href="#/progress" variants={rise}><span className="dx-ico"><Utensils size={22} aria-hidden /></span>
          <div><span>Meals recorded</span><strong><Count to={prog.recorded} /></strong>
            <small>{prog.adherence ? `${prog.adherence.eaten} of ${prog.adherence.of} eaten as planned` : 'Record meals in My Progress.'}</small></div><ChevronRight className="dx-go" size={18} aria-hidden /></motion.a>
      </motion.section>

      <div className="dx-grid">
        <motion.section className="dx-card dx-today" aria-label="Today's meals" variants={rise}>
          <div className="dx-head"><h2>Today’s meals</h2><a href={plan ? '#/plan' : '#/explore'}>{plan ? 'See the whole week' : 'View all recipes'} <ArrowRight size={15} aria-hidden /></a></div>
          {!p.has_profile && <p>No profile yet. <a href="#/profile">Set up My Profile</a> so the Dietitian can estimate your needs and plan your week.</p>}
          {p.has_profile && !plan && <p>No plan yet. Ask the Dietitian to draft your first 7 days; you review it before anything is final.</p>}
          {meals.length > 0 && <ul className="dx-meals">{meals.map(m => <TodayMeal key={m.slot} meal={m} />)}</ul>}
          {meals.length === 0 && spare.length > 0 && <>
            <p className="fine">From the recipe library, not suggestions for you:</p>
            <ul className="dx-meals">{spare.map(d => <li key={d.id} className="dx-meal">
              <a className="dx-meal-photo" href={`#/dish/${d.id}`} tabIndex={-1} aria-hidden><img src={d.photo.url} alt="" loading="lazy" /></a>
              <div className="dx-meal-body"><h3><a href={`#/dish/${d.id}`}>{d.title.replace(/ \(First-Party Keto Specification\)/, '')}</a></h3>
                <p className="meta">{[...d.cuisines.slice(0, 1), ...d.meals.slice(0, 1)].join(' · ') || 'Recipe'}</p></div></li>)}</ul></>}
        </motion.section>

        <motion.section className="dx-card dx-week" aria-label="Week completeness" variants={rise}>
          <div className="dx-head"><h2>This week’s nutrition</h2></div>
          {n && planned > 0 ? <>
            <div className="meter" role="img" aria-label={`${n.complete} calculated, ${n.lower_bound} partial, ${n.unknown} not calculable, of ${planned} meals`}>
              <i className="ok" style={{ flex: n.complete }} /><i className="part" style={{ flex: n.lower_bound }} /><i className="unk" style={{ flex: n.unknown }} />
            </div>
            <ul className="legend"><li><i className="ok" />{n.complete} calculated</li><li><i className="part" />{n.lower_bound} partial (at least)</li><li><i className="unk" />{n.unknown} not calculable</li></ul>
            {plan?.summary.limits?.map(l => <p key={l} className="fine">{l}</p>)}
          </> : <p className="fine">Once you have a plan, this shows how many of its meals have nutrition that can be worked out. Missing figures are never counted as zero.</p>}
          <div className="dx-bars" aria-hidden><i /><i /><i /><i /><i /></div>
          <Leaf className="dx-leaf w1" /><Leaf className="dx-leaf w2" />
        </motion.section>
      </div>

      <div className="dx-grid dx-low">
        <motion.a className="dx-banner" href="#/explore" variants={rise} aria-label="Explore recipes">
          {banner && <img src={banner.photo.url} alt="" />}
          <div><Sparkles size={22} aria-hidden /><h2>Explore recipes</h2><p>Browse the whole library, with the nutrition we can work out and the gaps we can’t.</p>
            <span className="btn primary">Explore recipes <ArrowRight size={16} aria-hidden /></span></div>
        </motion.a>
        <motion.section className="dx-card dx-short" aria-label="Shortcuts" variants={rise}>
          <div className="dx-head"><h2>Shortcuts</h2></div>
          <ul className="shortcuts">
            <li><a href="#/progress"><TrendingUp size={18} aria-hidden />My Progress<ChevronRight size={16} aria-hidden /></a></li>
            <li><a href="#/explore"><Sparkles size={18} aria-hidden />Browse recipes<ChevronRight size={16} aria-hidden /></a></li>
            <li><a href="#/profile"><UserRound size={18} aria-hidden />Edit my profile<ChevronRight size={16} aria-hidden /></a></li>
          </ul>
        </motion.section>
      </div>
      {credits.length > 0 && <p className="fine dx-credit">Photos from the recipe library: {credits.map(d => `${d.title.replace(/ \(First-Party Keto Specification\)/, '')} by ${d.photo.creator.slice(0, 40)} (${d.photo.licence})`).join('; ')}.</p>}
    </motion.div>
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
