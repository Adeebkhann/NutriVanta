import { useCallback, useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { ArrowLeft, ArrowRight, X } from 'lucide-react'
import { api, type Card, type LibraryRecipe } from './api'
import { Disc, SCHEMES, clean, facts, short } from './FoodShowcase'
import { useLoad } from './ui'
import { Mark, Wordmark } from './art'

// Dishes with good photos from the licensed recipe library. Everything shown about them comes from the recipe data.
const PREFER = ['WB-4517540', 'WB-4606890', 'WB-4514693', 'WB-4518400', 'WB-4684928', 'WB-4512644', 'WB-4515532', 'WB-4515105']
const BASE = { q: '', cuisine: 'Indian', meal: '', diet: 'vegetarian' as const, tag: '', exclude: '', photo_only: true, quick: false, everyday: false, nutrition: true, page: 1, quality: '' as const, highlight: '' as const, keto: '' as const }

export async function loadDishes(): Promise<Card[]> {
  const [indian, everyday] = await Promise.all([api.library(BASE), api.library({ ...BASE, cuisine: '', everyday: true })])
  const seen = new Set<string>()
  const all = [...indian.recipes, ...everyday.recipes].filter(r => !seen.has(r.id) && seen.add(r.id))
  const picked = PREFER.map(id => all.find(r => r.id === id)).filter((r): r is Card => !!r)
  return (picked.length >= 3 ? picked : all).slice(0, 8)
}

function Macros({ c }: { c: Card }) {
  const ps = c.per_serving
  if (!ps) return <p className="hale-partial">{c.at_least ? `At least ${Math.round(c.at_least.energy ?? 0)} kcal, partial figures` : 'Nutrition not calculable'}</p>
  const cells: [number | null, string][] = [[ps.energy, 'kcal'], [ps.protein, 'g protein'], [ps.carbohydrate, 'g carbs']]
  return (
    <>
      <dl className="hale-macros">{cells.filter(([v]) => v !== null).map(([v, u]) => <div key={u}><dd>{Math.round(v as number)}</dd><dt>{u}</dt></div>)}</dl>
      <p className="hale-basis">{ps.basis === 'serving' ? 'per serving' : 'for the whole recipe'}</p>
    </>
  )
}

function Inside({ card, onClose, scheme }: { card: Card; onClose: () => void; scheme: (typeof SCHEMES)[number] }) {
  const d = useLoad(() => api.libraryRecipe(card.id), `inside ${card.id}`)
  const closeRef = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null
    closeRef.current?.focus()
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', key)
    return () => { window.removeEventListener('keydown', key); prev?.focus() }
  }, [onClose])
  const r: LibraryRecipe | null = d.data
  const items = (r?.ingredients ?? []).map(i => i.text).filter((t): t is string => !!t).slice(0, 12)
  return (
    <div className="inside-scrim" onClick={onClose}>
      <motion.div className="inside" role="dialog" aria-modal="true" aria-label={`Inside ${short(card.title)}`} onClick={e => e.stopPropagation()}
        initial={{ opacity: 0, y: 24, scale: .97 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: .4, ease: [.22, .7, .2, 1] }}>
        <div className="inside-art" style={{ background: scheme.bg }}><Disc c={card} eager /></div>
        <div className="inside-body">
          <button ref={closeRef} type="button" className="inside-x" aria-label="Close" onClick={onClose}><X size={18} aria-hidden /></button>
          <p className="hale-kick-s">{[...card.cuisines.slice(0, 2), ...card.meals.slice(0, 1)].join(' · ')}</p>
          <h2>{short(card.title)}</h2>
          <h3>Inside</h3>
          {items.length ? <ul className="inside-chips">{items.map(t => <li key={t}>{t}</li>)}</ul> : <p className="inside-note">{d.error ? 'The ingredient list could not be loaded.' : 'Loading the ingredients…'}</p>}
          <Macros c={card} />
          <p className="inside-note">{card.allergens.length ? `Contains, from ingredient names: ${card.allergens.join(', ')}.` : 'No listed allergen was found in the ingredient names. That can be wrong.'}</p>
          <p className="inside-note">{card.photo ? `Photo: ${card.photo.creator.slice(0, 40)}, ${card.photo.licence}. ` : ''}Recipe from the Wikibooks Cookbook, not kitchen-tested.</p>
          <a className="hale-btn" style={{ ['--btn' as string]: scheme.bg, ['--btn-fg' as string]: '#fff' }} href={cta().href} onClick={member() ? enter : undefined}>{cta().text}</a>
        </div>
      </motion.div>
    </div>
  )
}

// Signed-in people can revisit this page at #/welcome: the buttons then lead to their dashboard.
const member = () => document.documentElement.dataset.member === '1'
const enter = () => { sessionStorage.setItem('nv-welcomed', '1'); window.dispatchEvent(new Event('nv-enter')) }
const cta = () => member() ? { href: '#/', text: 'Open my dashboard' } : { href: '#/register', text: 'Create your account' }

// Deep colours from the design brief: forest, terracotta, navy, burgundy, mustard, sage.
const DEEP = [
  { name: 'deep', bg: '#123D32', fg: '#FFFFFF', chip: 'rgba(255,255,255,.14)', btn: '#FFFFFF', btnFg: '#123D32', ring: 'rgba(255,255,255,.2)' },
  { name: 'deep', bg: '#A94F32', fg: '#FFFFFF', chip: 'rgba(255,255,255,.16)', btn: '#FFFFFF', btnFg: '#7A3420', ring: 'rgba(255,255,255,.22)' },
  { name: 'deep', bg: '#192C50', fg: '#FFFFFF', chip: 'rgba(255,255,255,.14)', btn: '#FFFFFF', btnFg: '#192C50', ring: 'rgba(255,255,255,.2)' },
  { name: 'deep', bg: '#54243D', fg: '#FFFFFF', chip: 'rgba(255,255,255,.14)', btn: '#FFFFFF', btnFg: '#54243D', ring: 'rgba(255,255,255,.2)' },
  { name: 'deep', bg: '#B28B35', fg: '#1F1604', chip: 'rgba(31,22,4,.12)', btn: '#1F1604', btnFg: '#FFFFFF', ring: 'rgba(31,22,4,.18)' },
  { name: 'deep', bg: '#A5B5A0', fg: '#0E2A1D', chip: 'rgba(14,42,29,.12)', btn: '#0E2A1D', btnFg: '#FFFFFF', ring: 'rgba(14,42,29,.18)' },
  { name: 'deep', bg: '#0F0F0F', fg: '#FFFFFF', chip: 'rgba(255,255,255,.14)', btn: '#4ADE80', btnFg: '#0F0F0F', ring: 'rgba(255,255,255,.2)' },
]

export default function FoodHero() {
  const found = useLoad(loadDishes, 'hero dishes')
  const items = found.data ?? []
  const n = items.length
  const reduce = useReducedMotion()
  const [i, setI] = useState(0)
  const [dir, setDir] = useState(1)
  const [auto, setAuto] = useState(true)
  const [hold, setHold] = useState(false)
  const [open, setOpen] = useState(false)
  const resume = useRef<ReturnType<typeof setTimeout>>(undefined)
  const go = useCallback((to: number, manual = true) => { if (!n) return; const t = (to + n) % n; setDir(to >= i ? 1 : -1); setI(t); if (manual) { setAuto(false); clearTimeout(resume.current); resume.current = setTimeout(() => setAuto(true), 12000) } }, [n, i])
  useEffect(() => {
    if (!auto || hold || open || n < 2) return
    const t = setTimeout(() => go(i + 1, false), reduce ? 8000 : 6000)
    return () => clearTimeout(t)
  }, [auto, hold, reduce, open, n, i, go])
  const cur = items[i]
  const scheme = DEEP[i % DEEP.length]
  const nx = [items[(i + 1) % Math.max(n, 1)], items[(i + 2) % Math.max(n, 1)]]
  const spin = reduce ? 0 : 1
  const ease = [.22, .7, .2, 1] as const
  const closeInside = useCallback(() => setOpen(false), [])
  return (
    <section className="hale" aria-roledescription="carousel" aria-label="Featured dishes"
      style={{ ['--bg' as string]: scheme.bg, ['--fg' as string]: scheme.fg, ['--chip' as string]: scheme.chip, ['--btn' as string]: scheme.btn, ['--btn-fg' as string]: scheme.btnFg, ['--ring' as string]: scheme.ring, ['--wm' as string]: scheme.fg === '#FFFFFF' ? '#4ADE80' : '#14532D' }}
      onMouseEnter={() => setHold(true)} onMouseLeave={() => setHold(false)} onFocus={() => setHold(true)} onBlur={() => setHold(false)}
      onKeyDown={e => { if (e.key === 'ArrowRight') go(i + 1); if (e.key === 'ArrowLeft') go(i - 1) }}>
      <header className="hale-nav">
        <a className="brand" href={member() ? '#/welcome' : '#/'}><Mark /><Wordmark /></a>
        <nav aria-label="Account"><a href="#/about">About</a>{member() ? <a className="hale-link-btn" href="#/" onClick={enter}>Dashboard</a> : <a className="hale-link-btn" href="#/login">Sign in</a>}</nav>
      </header>
      <div className="hale-grid">
        <div className="hale-copy" aria-live="polite">
          <h1 className="hale-kick">Healthy food, planned around you.</h1>
          {cur && (
            <AnimatePresence mode="wait" initial={false}>
              <motion.div key={cur.id} initial={{ opacity: 0, y: spin * 22 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: spin * -14 }} transition={{ duration: reduce ? 0 : .45, ease }}>
                <p className="hale-count">Featured dish, {i + 1} of {n}</p>
                <h2 className="hale-title">{short(cur.title)}</h2>
                <p className="hale-sub">{[...cur.cuisines.slice(0, 2), ...cur.meals.slice(0, 1)].join(' · ')}{cur.time_text ? ` · ${cur.time_text}` : ''}</p>
                <Macros c={cur} />
              </motion.div>
            </AnimatePresence>
          )}
          <div className="hale-actions">
            <a className="hale-btn" href={cta().href} onClick={member() ? enter : undefined}>{cta().text}</a>
            <button type="button" className="hale-text-btn" onClick={() => setOpen(true)} disabled={!cur}>See what’s inside</button>
          </div>
        </div>
        <div className="hale-art" aria-hidden={!cur}>
          <motion.span className="ring r2" animate={{ rotate: i * 60 }} transition={{ duration: reduce ? 0 : 1.2, ease }} />
          <motion.span className="ring r1" animate={{ rotate: i * -60 }} transition={{ duration: reduce ? 0 : 1.2, ease }}><i /></motion.span>
          <AnimatePresence mode="popLayout" initial>
            {cur && <motion.div key={cur.id} className="hale-main" initial={{ opacity: 0, scale: .82, rotate: spin * -110 * dir }} animate={{ opacity: 1, scale: 1, rotate: 0 }} exit={{ opacity: 0, scale: .9, rotate: spin * 70 * dir }} transition={{ duration: reduce ? 0 : 1, ease }}><Disc c={cur} eager /></motion.div>}
          </AnimatePresence>
          {n > 2 && [0, 1].map(k => (
            <button key={nx[k].id} type="button" className={`hale-corner c${k + 1}`} tabIndex={-1} aria-hidden onClick={() => go(i + k + 1)}><Disc c={nx[k]} /></button>
          ))}
        </div>
      </div>
      {n > 0 && (
        <div className="hale-dock" role="group" aria-label="Choose a dish">
          <button type="button" aria-label="Previous dish" onClick={() => go(i - 1)}><ArrowLeft size={16} aria-hidden /></button>
          {items.map((c, k) => k === i
            ? <span key={c.id} className="dock-on"><Disc c={c} /><b>{short(c.title)}</b></span>
            : <button key={c.id} type="button" className="dock-thumb" aria-label={`Show ${short(c.title)}`} onClick={() => go(k)}><Disc c={c} /></button>)}
          <button type="button" aria-label="Next dish" onClick={() => go(i + 1)}><ArrowRight size={16} aria-hidden /></button>
        </div>
      )}
      {open && cur && <Inside card={cur} scheme={scheme} onClose={closeInside} />}
    </section>
  )
}
