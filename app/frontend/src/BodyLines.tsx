import { motion, useReducedMotion } from 'motion/react'
import type { CSSProperties } from 'react'

type Props = {
  height: number | null; weight: number | null
  onHeight: (v: number | null) => void; onWeight: (v: number | null) => void
}
const H = { min: 120, max: 230, start: 165 }
const W = { min: 30, max: 200, start: 62 }
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))

// A simple figure that follows the two lines. It is only a picture of the numbers, not a judgement.
function Figure({ height, weight, set }: { height: number; weight: number; set: boolean }) {
  const reduce = useReducedMotion()
  const t = (clamp(height, H.min, H.max) - H.min) / (H.max - H.min)
  const u = (clamp(weight, W.min, W.max) - W.min) / (W.max - W.min)
  const fig = 112 + t * 78            // head to feet
  const half = 11 + u * 22            // half the shoulder width
  const feet = 196, top = feet - fig, cx = 70, r = 10
  const sh = top + r * 2 + 5, hip = feet - fig * 0.47
  const arm = fig * 0.3, limb = 7 + u * 6
  const spring = reduce ? { duration: 0 } : { type: 'spring' as const, stiffness: 90, damping: 17, mass: .8 }
  return (
    <svg className={set ? 'figure' : 'figure idle'} viewBox="0 0 140 210" role="img" aria-label={`Figure drawn at ${Math.round(height)} cm and ${Math.round(weight)} kg`}>
      <ellipse className="fig-shadow" cx={cx} cy={feet + 6} rx={26 + u * 14} ry="4" />
      <motion.line className="fig-dim" x1="14" x2="14" animate={{ y1: top, y2: feet }} transition={spring} />
      <motion.line className="fig-tick" x1="9" x2="19" animate={{ y1: top, y2: top }} transition={spring} />
      <motion.line className="fig-tick" x1="9" x2="19" animate={{ y1: feet, y2: feet }} transition={spring} />
      <motion.line className="fig-limb" animate={{ x1: cx - half * 0.5, y1: hip, x2: cx - half * 0.55, y2: feet - 3, strokeWidth: limb }} transition={spring} />
      <motion.line className="fig-limb" animate={{ x1: cx + half * 0.5, y1: hip, x2: cx + half * 0.55, y2: feet - 3, strokeWidth: limb }} transition={spring} />
      <motion.line className="fig-limb arm" animate={{ x1: cx - half + 2, y1: sh + 7, x2: cx - half - 7, y2: sh + 7 + arm, strokeWidth: limb * .7 }} transition={spring} />
      <motion.line className="fig-limb arm" animate={{ x1: cx + half - 2, y1: sh + 7, x2: cx + half + 7, y2: sh + 7 + arm, strokeWidth: limb * .7 }} transition={spring} />
      <motion.rect className="fig-body" rx={13} animate={{ x: cx - half, width: half * 2, y: sh, height: hip - sh + 6 }} transition={spring} />
      <motion.circle className="fig-head" cx={cx} r={r} animate={{ cy: top + r }} transition={spring} />
    </svg>
  )
}

function Line({ id, label, unit, min, max, start, value, onChange, step, name, lo, hi }: {
  id: string; label: string; unit: string; min: number; max: number; start: number; value: number | null
  onChange: (v: number | null) => void; step: number; name: string; lo: number; hi: number
}) {
  const shown = value ?? start
  const pct = ((clamp(shown, min, max) - min) / (max - min)) * 100
  return (
    <div className="line-set">
      <div className="line-top">
        <span>{label}</span>
        <label className="line-num"><input type="number" aria-label={name} min={lo} max={hi} step={step} value={value ?? ''} placeholder="–" autoComplete="off"
          onChange={e => onChange(e.target.value === '' ? null : Number(e.target.value))} />{unit}</label>
      </div>
      <input id={id} type="range" aria-label={`Drag to set ${label.toLowerCase()}`} min={min} max={max} step={step} value={clamp(shown, min, max)}
        className={value === null ? 'unset' : ''} style={{ ['--p' as string]: `${pct}%` } as CSSProperties}
        aria-valuetext={value === null ? 'Not set' : `${value} ${unit}`}
        onChange={e => onChange(Number(e.target.value))} />
    </div>
  )
}

export default function BodyLines({ height, weight, onHeight, onWeight }: Props) {
  return (
    <div className="body-lines">
      <Figure height={height ?? H.start} weight={weight ?? W.start} set={height !== null || weight !== null} />
      <div className="lines">
        <Line id="h-line" label="Height" unit="cm" name="Height in cm" min={H.min} max={H.max} lo={120} hi={230} start={H.start} step={1} value={height} onChange={onHeight} />
        <Line id="w-line" label="Weight" unit="kg" name="Current weight in kg" min={W.min} max={W.max} lo={30} hi={300} start={W.start} step={0.5} value={weight} onChange={onWeight} />
      </div>
    </div>
  )
}
