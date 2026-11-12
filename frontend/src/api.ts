import { useEffect, useState } from 'react'

export async function jget(url: string): Promise<any> {
  const r = await fetch(url)
  if (!r.ok) throw new Error(`${url}: ${r.status}`)
  return r.json()
}
export async function jpost(url: string, body: any): Promise<any> {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!r.ok) throw new Error(`${url}: ${r.status}`)
  return r.json()
}

export function useJson(url: string | null, delay = 0): { data: any; error: string | null; loading: boolean } {
  const [s, set] = useState<{ data: any; error: string | null; loading: boolean }>({ data: null, error: null, loading: !!url })
  useEffect(() => {
    if (!url) return
    let live = true
    set((p) => ({ ...p, loading: true }))
    const t = setTimeout(() => {
      jget(url).then((d) => live && set({ data: d, error: null, loading: false }))
        .catch((e) => live && set((p) => ({ data: p.data, error: String(e.message || e), loading: false })))
    }, delay)
    return () => { live = false; clearTimeout(t) }
  }, [url, delay])
  return s
}

// ---------- colour helpers (palette: forest, copper, bone)
const FOREST: [number, number, number] = [1, 51, 40]
const COPPER: [number, number, number] = [204, 139, 101]
const BONE: [number, number, number] = [227, 220, 210]
const mix = (a: number[], b: number[], t: number) => a.map((v, i) => Math.round(v + (b[i] - v) * t))
const rgb = (c: number[]) => `rgb(${c[0]},${c[1]},${c[2]})`

/** Phase in [-pi, pi] -> colour; symmetric ramp forest -> copper -> bone. */
export function phaseColor(p: number): string {
  const t = Math.min(1, Math.abs(p) / Math.PI)
  return rgb(t < 0.5 ? mix([15, 74, 59], COPPER, t * 2) : mix(COPPER, BONE, (t - 0.5) * 2))
}
/** 0 (cheap) .. 1 (at the cap) */
export function heat(t: number): string {
  return rgb(mix([15, 74, 59], COPPER, Math.max(0, Math.min(1, t))))
}
export const fmt = (v: number | null | undefined, d = 2) => (v == null || Number.isNaN(v) ? '–' : v.toFixed(d))
export const pct = (v: number | null | undefined, d = 0) => (v == null ? '–' : (v * 100).toFixed(d) + '%')
export const C = { forest: '#013328', forestHi: '#0f4a3b', forestLo: '#00241c', bone: '#E3DCD2', copper: '#CC8B65', copperDeep: '#8f5532', soot: '#100C0D' }
