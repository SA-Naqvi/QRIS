import { useCallback, useEffect, useRef, useState } from 'react'
import { jpost } from './api'

export type RunOpts = { name: string; reps: number; cvar: number | null; seed: number; maxiter: number; mu: number }

/** Starts a live QAOA job and follows its server-sent events. */
export function useQaoa() {
  const [state, setState] = useState<'idle' | 'running' | 'done' | 'error'>('idle')
  const [evals, setEvals] = useState<[number, number][]>([])
  const [result, setResult] = useState<any>(null)
  const [error, setError] = useState('')
  const [target, setTarget] = useState(0)
  const es = useRef<EventSource | null>(null)

  useEffect(() => () => es.current?.close(), [])
  const reset = useCallback(() => { es.current?.close(); setState('idle'); setEvals([]); setResult(null); setError('') }, [])

  const run = useCallback(async (o: RunOpts) => {
    es.current?.close()
    setState('running'); setEvals([]); setResult(null); setError(''); setTarget(o.maxiter)
    try {
      const { job_id } = await jpost('/api/qaoa/run', o)
      const src = new EventSource(`/api/qaoa/${job_id}/events`)
      es.current = src
      const buf: [number, number][] = []
      src.addEventListener('eval', (e: any) => { const d = JSON.parse(e.data); buf.push([d.n, d.value]); setEvals([...buf]) })
      src.addEventListener('done', (e: any) => { setResult(JSON.parse(e.data).result); setState('done'); src.close() })
      src.addEventListener('error', (e: any) => { if (e.data) { setError(JSON.parse(e.data).message); setState('error'); src.close() } })
    } catch (e: any) { setError(String(e.message || e)); setState('error') }
  }, [])

  return { state, evals, result, error, target, run, reset }
}
