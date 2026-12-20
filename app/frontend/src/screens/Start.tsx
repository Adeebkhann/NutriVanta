import { useEffect, useRef } from 'react'
import { ArrowRight, CalendarDays, Check, MessageCircle, ShieldCheck, Leaf, UserRound } from 'lucide-react'
import FoodHero from '../FoodHero'

// Real, licensed photos from the project's recipe library (credits are shown in the footer).
const PHOTOS = {
  dal: { src: '/recipe-images/p00241.jpg', name: 'Dal Makhani', credit: 'Radhikamprabhu82', licence: 'CC BY-SA 4.0' },
  paneer: { src: '/recipe-images/p00188.jpg', name: 'Matar Paneer', credit: 'Sonja Pauen - Stanhopea', licence: 'CC BY 2.0 de' },
  chole: { src: '/recipe-images/p00062.jpg', name: 'Cholley (chickpea curry)', credit: 'Simon Law (sfllaw)', licence: 'CC BY-SA 2.0' },
  idli: { src: '/recipe-images/p00144.jpg', name: 'Idli', credit: 'Nick Gray', licence: 'CC BY-SA 2.0' },
}
const FEATURES = [
  { icon: Leaf, title: 'Indian-first meals', text: 'Seven-day plans from dishes that suit your food pattern, region and dislikes.' },
  { icon: CalendarDays, title: 'You stay in charge', text: 'Swap a dish or change a portion. Nothing changes until you say yes.' },
  { icon: ShieldCheck, title: 'Honest numbers', text: 'Calories are calculated, partial or unknown, and never guessed.' },
]
const STEPS = [
  { icon: UserRound, title: 'Tell us about you', text: 'Food pattern, region, goal and anything you avoid.' },
  { icon: CalendarDays, title: 'Get your week', text: 'A seven-day plan you can review, swap and approve.' },
  { icon: MessageCircle, title: 'Ask when unsure', text: 'The AI Dietitian explains any dish or number.' },
]

function useReveal() {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const root = ref.current
    if (!root) return
    const els = root.querySelectorAll<HTMLElement>('[data-reveal]')
    if (!('IntersectionObserver' in window) || matchMedia('(prefers-reduced-motion: reduce)').matches) { els.forEach(e => e.classList.add('in')); return }
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target) } }), { threshold: .15 })
    els.forEach(e => io.observe(e))
    return () => io.disconnect()
  }, [])
  return ref
}

function Shot({ p, className = '' }: { p: typeof PHOTOS.dal; className?: string }) {
  return <figure className={`shot ${className}`}><img src={p.src} alt={p.name} loading="eager" /><figcaption>{p.name}</figcaption></figure>
}

export default function Start() {
  const ref = useReveal()
  return (
    <div className="land" ref={ref}>
      <FoodHero />

      <main id="main" tabIndex={-1} className="land-main">
        <section className="split" data-reveal>
          <div>
            <p className="kick">Your week</p>
            <h2>A plan you can read at a glance</h2>
            <p>Every day lists its meals. Each meal says whether its nutrition is calculated, partial or not known, so you always see what the numbers can and cannot tell you.</p>
            <ul className="ticks">
              <li><Check size={18} aria-hidden />Swap any dish for another that fits</li>
              <li><Check size={18} aria-hidden />Change a portion, the day adds up again</li>
              <li><Check size={18} aria-hidden />Approve the week when you are happy</li>
            </ul>
          </div>
          <div className="window" aria-hidden="true">
            <div className="window-bar"><i /><i /><i /><span>My Diet Plan</span></div>
            <div className="window-days"><b>Day 1</b><span>Day 2</span><span>Day 3</span><span>Day 4</span></div>
            {[[PHOTOS.idli, 'Breakfast', 'Calculated'], [PHOTOS.dal, 'Lunch', 'Calculated'], [PHOTOS.paneer, 'Dinner', 'Partial']].map(([p, slot, tag]) => (
              <div className="window-row" key={slot as string}>
                <img src={(p as typeof PHOTOS.dal).src} alt="" />
                <div><small>{slot as string}</small><b>{(p as typeof PHOTOS.dal).name}</b></div>
                <span className={`state ${tag === 'Partial' ? 'warm' : ''}`}>{tag as string}</span>
              </div>
            ))}
            <p className="window-note">Illustration only</p>
          </div>
        </section>

        <section className="steps" data-reveal aria-labelledby="how">
          <h2 id="how">How it works</h2>
          <ol>
            {STEPS.map(({ icon: Icon, title, text }, i) => (
              <li key={title}><span className="step-no">0{i + 1}</span><Icon size={22} aria-hidden /><h3>{title}</h3><p>{text}</p></li>
            ))}
          </ol>
        </section>

        <section className="features" data-reveal>
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <div key={title}><span className="feature-ico" aria-hidden><Icon size={20} /></span><h3>{title}</h3><p>{text}</p></div>
          ))}
        </section>

        <section className="split reverse" data-reveal>
          <div className="chatmock" aria-hidden="true">
            <p className="q">Why paneer for dinner?</p>
            <p className="a">It fits your food pattern, you have not had it this week, and it is not on your avoid list. I cannot say it is right for you medically.</p>
            <p className="q">How much protein does this meal give?</p>
            <p className="a">The recipe lists its ingredients, so I add them up from the food data. Missing ones are shown as unknown, never zero.</p>
          </div>
          <div>
            <p className="kick">AI Dietitian</p>
            <h2>Ask, and get a straight answer</h2>
            <p>Questions about a dish, a number or your plan are answered from the food data and your profile. It only suggests; nothing changes until you say yes.</p>
          </div>
        </section>

        <section className="cta" data-reveal>
          <img src={PHOTOS.dal.src} alt="" />
          <div><h2>Ready for a plan that fits you?</h2><p>Create a demo account in under a minute.</p><a className="btn light" onClick={() => { if (document.documentElement.dataset.member === '1') { sessionStorage.setItem('nv-welcomed', '1'); window.dispatchEvent(new Event('nv-enter')) } }} href={document.documentElement.dataset.member === '1' ? '#/' : '#/register'}>{document.documentElement.dataset.member === '1' ? 'Open my dashboard' : 'Get started'}<ArrowRight size={18} aria-hidden /></a></div>
        </section>
      </main>

      <footer className="land-foot">
        <div><strong>NutriVanta</strong><span>A demonstration, not medical advice.</span><a href="#/about">About</a></div>
        <p>Photos from Wikimedia Commons: {Object.values(PHOTOS).map(p => `${p.name} by ${p.credit} (${p.licence})`).join('; ')}.</p>
      </footer>
    </div>
  )
}
