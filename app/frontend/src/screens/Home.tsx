import { ArrowRight, MessageSquareText, Send } from 'lucide-react'
import { motion, useMotionValue, useReducedMotion, useSpring } from 'motion/react'
import { useState, type PointerEvent, type ReactNode } from 'react'
import { api, type Account, type LibraryRecipe } from '../api'
import { useLoad } from '../ui'
import { askFromElsewhere } from './Ask'

// Library recipes whose source photos were picked for this page. If one is missing, its tile is left out.
const HERO = ['WB-4517540', 'WB-4515532', 'WB-4518190', 'WB-4615199']
const PATH_PHOTOS = { plan: 'WB-4515105', recipes: 'WB-4630344' }

const photos = () => Promise.all([...HERO, PATH_PHOTOS.plan, PATH_PHOTOS.recipes].map(id => api.libraryRecipe(id).catch(() => null)))
const short = (title: string) => title.replace(/\s*\(.*\)/, '')

/** A gentle 3D tilt that follows the pointer. Still for reduced motion and touch. */
function Tilt({ children }: { children: ReactNode }) {
  const still = useReducedMotion()
  const x = useMotionValue(0), y = useMotionValue(0)
  const rotateX = useSpring(x, { stiffness: 120, damping: 18 }), rotateY = useSpring(y, { stiffness: 120, damping: 18 })
  const move = (e: PointerEvent<HTMLDivElement>) => {
    if (still || e.pointerType !== 'mouse') return
    const box = e.currentTarget.getBoundingClientRect()
    y.set(((e.clientX - box.left) / box.width - .5) * 7)
    x.set(((e.clientY - box.top) / box.height - .5) * -7)
  }
  return (
    <div onPointerMove={move} onPointerLeave={() => { x.set(0); y.set(0) }} style={{ perspective: 1200 }}>
      <motion.div className="collage collage-tilt" style={{ rotateX, rotateY }}>{children}</motion.div>
    </div>
  )
}

function Reveal({ children, label }: { children: ReactNode; label: string }) {
  const still = useReducedMotion()
  return (
    <motion.section aria-label={label} initial={still ? false : { opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: .15 }} transition={{ duration: .5 }}>{children}</motion.section>
  )
}

export default function Home({ account }: { account: Account | null }) {
  const [question, setQuestion] = useState('')
  const found = useLoad(photos, 'home-photos')
  const options = useLoad(api.libraryOptions, 'library-options')
  const about = useLoad(api.about, 'about')
  const shots = found.data ?? []
  const hero = shots.slice(0, HERO.length).filter((r): r is LibraryRecipe => !!r?.photo)
  const planPhoto = shots[HERO.length]?.photo, recipePhoto = shots[HERO.length + 1]?.photo
  const credited = shots.filter((r): r is LibraryRecipe => !!r?.photo)
  const saved = account?.profile

  return (
    <>
      <section className="hero">
        <div>
          <h1>Everyday meals that respect <em>your food rules.</em></h1>
          <p className="lede">1. Set up your profile & assessment → 2. Get your personalised diet plan → 3. Inspect portions, nutrition & verified sources.</p>
          <div className="actions">
            {account && !saved
              ? <a className="btn primary" href="#/profile">Get started: set up your profile<ArrowRight className="nudge" size={18} aria-hidden /></a>
              : <a className="btn primary" href="#/plan">Open your meal plan<ArrowRight className="nudge" size={18} aria-hidden /></a>}
            <a className="btn secondary" href="#/explore">Browse recipes</a>
          </div>
          <form className="composer" onSubmit={e => { e.preventDefault(); if (question.trim().length >= 3) askFromElsewhere(question) }}>
            <input aria-label="Quick food question" value={question} maxLength={300} autoComplete="off"
              placeholder="Compare protein in paneer and tofu" onChange={e => setQuestion(e.target.value)} />
            <button className="btn primary" type="submit" disabled={question.trim().length < 3}><Send size={18} aria-hidden />Ask now</button>
          </form>
          <p className="fine">Not for emergencies. Does not help with weight change or medical conditions.</p>
        </div>
        <div>
          {hero.length === HERO.length ? (
            <Tilt>
              {hero.map(r => (
                <a key={r.id} className="tile" href={`#/dish/${r.id}`}>
                  <img src={r.photo!.url} alt={`Photo from the source page for ${r.title}`} />
                  <span>{short(r.title)}</span>
                </a>
              ))}
            </Tilt>
          ) : <div className="skeleton" style={{ height: 420 }} aria-hidden />}
          {credited.length > 0 && (
            <details>
              <summary>Photo credits</summary>
              <ul className="fine">
                {credited.map(r => (
                  <li key={r.id}>{r.title}: {r.photo!.creator}, <a href={r.photo!.page_url} target="_blank" rel="noreferrer">source file</a>, {r.photo!.licence}. Resized and cropped.</li>
                ))}
              </ul>
            </details>
          )}
        </div>
      </section>

      <dl className="stats">
        <div><dt>vegetarian recipes</dt><dd>{options.data?.total.toLocaleString('en') ?? '—'}</dd></div>
        <div><dt>with a licensed photo</dt><dd>{options.data?.with_photo.toLocaleString('en') ?? '—'}</dd></div>
        <div><dt>food-composition records</dt><dd>{about.data?.composition_foods.toLocaleString('en') ?? '—'}</dd></div>
        <div><dt>knowledge sources</dt><dd>{about.data?.sources.length ?? '—'}</dd></div>
      </dl>

      <Reveal label="Where to start">
        <div className="section-head"><h2>Where would you like to start?</h2></div>
        <div className="paths">
          <a className="card path" href="#/plan">
            {planPhoto ? <img className="path-art" src={planPhoto.url} alt="" loading="lazy" /> : <div className="path-art" />}
            <div className="path-body">
              <h3>Meal planning</h3>
              <p className="meta">Breakfast to dinner from your choices. Swap anything you don't fancy.</p>
              <span className="path-go">Open your day<ArrowRight size={16} aria-hidden /></span>
            </div>
          </a>
          <a className="card path" href="#/explore">
            {recipePhoto ? <img className="path-art" src={recipePhoto.url} alt="" loading="lazy" /> : <div className="path-art" />}
            <div className="path-body">
              <h3>Recipe explorer</h3>
              <p className="meta">Search by dish or ingredient, filter, and see how complete each recipe is.</p>
              <span className="path-go">Explore recipes<ArrowRight size={16} aria-hidden /></span>
            </div>
          </a>
          <a className="card path" href="#/ask">
            <div className="path-art icon"><MessageSquareText size={56} strokeWidth={1.25} aria-hidden /></div>
            <div className="path-body">
              <h3>Nutrition assistant</h3>
              <p className="meta">Numbers from food tables, explanations from cited sources.</p>
              <span className="path-go">Ask a question<ArrowRight size={16} aria-hidden /></span>
            </div>
          </a>
        </div>
      </Reveal>

      <Reveal label="Your profile">
        <div className="card welcome">
          <div>
            <h2>{saved ? `Welcome back${saved.display_name ? `, ${saved.display_name}` : ''}` : 'Tell us once what you don’t eat'}</h2>
            <p>{saved
              ? saved.exclusions.length ? `Every plan and swap leaves out: ${saved.exclusions.join(', ')}.` : 'Your saved choices are applied to every plan and swap.'
              : 'Save exclusions, favourites and meal times, and every plan follows them.'}</p>
          </div>
          <a className="btn primary" href="#/profile">{saved ? 'Edit profile' : 'Set up your profile'}</a>
        </div>
      </Reveal>
    </>
  )
}
