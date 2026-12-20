import { Cooking } from './art'
import { AlertCircle, RotateCw } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'

export function useLoad<T>(load: () => Promise<T>, key: string) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let live = true
    setData(null); setError('')
    load().then(d => live && setData(d), e => live && setError((e as Error).message))
    return () => { live = false }
  }, [key, attempt])
  const retry = useCallback(() => setAttempt(a => a + 1), [])
  return { data, error, retry }
}

export const Failure = ({ message, retry }: { message: string; retry?: () => void }) => (
  <div className="panel panel-caution" role="alert">
    <AlertCircle size={22} strokeWidth={1.75} aria-hidden />
    <div>
      <p>{message}</p>
      {retry && <button className="btn secondary" onClick={retry}><RotateCw size={18} aria-hidden />Retry</button>}
    </div>
  </div>
)

export const Skeleton = ({ label }: { cards?: number; label: string }) => (
  <div className="cooking-wrap" role="status" aria-label={label}>
    <Cooking />
    <p className="cooking-label" aria-hidden>{label.replace(/\.*$/, '')}…</p>
  </div>
)

// A dish with no photograph gets a plain coloured tile with its initial, so a thin record still looks intentional.
const TINTS = ['#1F1F1F','#2B2B2B','#15803D','#333333','#14532D','#262626']
export const tint = (title: string) => TINTS[[...title].reduce((n, c) => (n * 31 + c.charCodeAt(0)) >>> 0, 7) % TINTS.length]
export const Thumb = ({ title, photo, size = 64 }: { title: string; photo?: { url: string } | null; size?: number }) => photo
  ? <img className="thumb" src={photo.url} alt="" width={size} height={size} loading="lazy" />
  : <div className="thumb" style={{ background: tint(title), width: size, height: size }} aria-hidden>{title.trim()[0]?.toUpperCase()}</div>
