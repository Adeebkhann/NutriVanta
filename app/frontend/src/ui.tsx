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

export const Skeleton = ({ cards = 3, label }: { cards?: number; label: string }) => (
  <div className="grid" role="status" aria-label={label}>
    {Array.from({ length: cards }, (_, i) => <div key={i} className="skeleton card-skeleton" />)}
  </div>
)
