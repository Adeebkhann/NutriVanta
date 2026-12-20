import { DishArt } from './DishArt'
import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { ArrowLeft, ArrowRight, ArrowUpRight } from 'lucide-react'
import { KETO, type Card } from './api'
import { tint } from './ui'

// One colour family per dish, in this order, so neighbours always differ.
export const SCHEMES = [
  { name: 'White', bg: '#FFFFFF', fg: '#0F0F0F', chip: 'rgba(21,128,61,.1)', btn: '#15803D', btnFg: '#FFFFFF' },
  { name: 'Mist', bg: '#F1F8F3', fg: '#0F0F0F', chip: 'rgba(21,128,61,.12)', btn: '#0F0F0F', btnFg: '#FFFFFF' },
]
export const clean = (t: string) => t.replace(' (First-Party Keto Specification)', '')
export const short = (t: string) => clean(t).replace(/\s*\(.*\)\s*/g, '').replace(/\s+I{1,3}$/, '')

export function facts(c: Card): string[] {
  const ps = c.per_serving
  if (ps) return [ps.energy === null ? 'Energy not reported' : `${Math.round(ps.energy)} kcal`, ps.protein === null ? '' : `${Math.round(ps.protein)} g protein`, ps.carbohydrate === null ? '' : `${Math.round(ps.carbohydrate)} g carbs`].filter(Boolean).concat(ps.basis === 'serving' ? [] : ['whole recipe'])
  if (c.at_least) return [`At least ${Math.round(c.at_least.energy ?? 0)} kcal · partial`]
  return ['Nutrition not calculable']
}

export function Disc({ c, className = '', eager }: { c: Card; className?: string; eager?: boolean }) {
  return c.photo
    ? <img className={`disc ${className}`} src={c.photo.url} alt="" loading={eager ? undefined : 'lazy'} />
    : <span className={`disc art-disc ${className}`}><DishArt ingredients={c.main_ingredients} title={c.title} meals={c.meals} cuisines={c.cuisines} diet={c.diet} keto={c.keto} /></span>
}

export default function FoodShowcase({ items, label, href }: { items: Card[]; label: string; href?: (c: Card) => string }) {
  const [i, setI] = useState(0)
  const [dir, setDir] = useState(1)
  const reduce = useReducedMotion()
  useEffect(() => { setI(0) }, [items])
  const n = items.length
  const cur = items[Math.min(i, n - 1)]
  const scheme = SCHEMES[Math.min(i, n - 1) % SCHEMES.length]
  const go = (to: number) => { if (!n) return; const t = (to + n) % n; setDir(t >= i ? 1 : -1); setI(t) }
  const orbit = useMemo(() => [1, 2, 3].filter(k => k < n).map(k => ({ item: items[(i + k) % n], at: (i + k) % n })), [items, i, n])
  if (!cur) return null
  const dur = reduce ? 0 : 0.65
  const ease = [0.22, 0.7, 0.2, 1] as const
  return (
    <section className="stage" aria-roledescription="carousel" aria-label={label}
      onKeyDown={e => { if (e.key === 'ArrowRight') go(i + 1); if (e.key === 'ArrowLeft') go(i - 1) }}>
      <div className="stage-card" style={{ background: scheme.bg, color: scheme.fg, ['--chip' as string]: scheme.chip, ['--btn' as string]: scheme.btn, ['--btn-fg' as string]: scheme.btnFg }}>
        <div className="stage-copy" aria-live="polite">
          <AnimatePresence mode="wait" initial={false} custom={dir}>
            <motion.div key={cur.id} custom={dir}
              initial={{ opacity: 0, x: reduce ? 0 : 28 * dir }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: reduce ? 0 : -28 * dir }} transition={{ duration: reduce ? 0 : 0.4, ease }}>
              <p className="stage-kicker">{[...cur.cuisines.slice(0, 2), ...cur.meals.slice(0, 1)].join(' · ') || 'Recipe'}</p>
              <h3 className="stage-title">{short(cur.title)}</h3>
              <ul className="stage-facts">{facts(cur).map(f => <li key={f}>{f}</li>)}{cur.keto && <li>{KETO[cur.keto]}</li>}</ul>
              <a className="stage-btn" href={href ? href(cur) : `#/dish/${cur.id}`}>View recipe<ArrowUpRight size={18} aria-hidden /></a>
              <p className="stage-credit">{cur.photo ? `Photo: ${cur.photo.creator.slice(0, 40)}, ${cur.photo.licence}` : cur.original_spec || cur.collection.startsWith('NutriVanta') ? 'Original specification · no photo available' : 'No photo available'}</p>
            </motion.div>
          </AnimatePresence>
        </div>
        <div className="stage-art">
          <AnimatePresence mode="popLayout" initial={false} custom={dir}>
            <motion.div key={cur.id} className="stage-main"
              initial={{ opacity: 0, scale: reduce ? 1 : 0.86, x: reduce ? 0 : 60 * dir, rotate: reduce ? 0 : 5 * dir }} animate={{ opacity: 1, scale: 1, x: 0, rotate: 0 }}
              exit={{ opacity: 0, scale: reduce ? 1 : 1.06, x: reduce ? 0 : -60 * dir }} transition={{ duration: dur, ease }}>
              <Disc c={cur} className="big" eager />
            </motion.div>
          </AnimatePresence>
          {orbit.map(({ item, at }, k) => (
            <button key={item.id} type="button" className={`orbit o${k + 1}`} aria-label={`Show ${short(item.title)}`} onClick={() => go(at)}><Disc c={item} /></button>
          ))}
        </div>
      </div>
      <div className="stage-nav">
        <button type="button" className="stage-arrow" aria-label="Previous dish" onClick={() => go(i - 1)}><ArrowLeft size={18} aria-hidden /></button>
        <div className="stage-thumbs" role="group" aria-label="Choose a dish">
          {items.map((c, k) => (
            <button key={c.id} type="button" className="thumb-btn" aria-label={short(c.title)} aria-pressed={k === i} onClick={() => go(k)}><Disc c={c} /></button>
          ))}
        </div>
        <button type="button" className="stage-arrow" aria-label="Next dish" onClick={() => go(i + 1)}><ArrowRight size={18} aria-hidden /></button>
      </div>
    </section>
  )
}
