import { unzipSync, zipSync, strToU8, strFromU8 } from 'fflate'
import type { Files } from './runtime'

export const defaults = {
  resize: false,
  mode: 'asset',
  percent: 50,
  filter: 'lanczos',
  pixel: true,
  block: 4,
  colors: 32 as number | null,
  output: 'compact',
  dither: false,
  alpha: 'default',
  threshold: 128,
  sampling: 'nearest',
}
export type Recipe = typeof defaults
export interface Stats {
  version: string
  bounds: { width: number; height: number; x: number; y: number }
  animations: Record<string, { duration: number; events: { time: number; name: string }[] }>
  counts: Record<string, number>
  textures: { name: string; width: number; height: number; bytes: number; utilization: number }[]
  bytes: Record<string, number>
  rgba8888Bytes: number
  utilization: number
  paletteSize?: number
}
export interface Bundle {
  files: Files
  stats: Stats
  warnings: string[]
  recipe: Recipe
}
export function formOf(files: Files) {
  const form = new FormData()
  for (const [name, bytes] of Object.entries(files))
    form.append('files', new Blob([new Uint8Array(bytes)]), name)
  return form
}
export async function request(form?: FormData, recipe?: Recipe): Promise<Bundle> {
  if (recipe) form!.append('recipe', JSON.stringify(recipe))
  const r = await fetch('/api/' + (form ? 'process' : 'sample'), {
    method: 'POST',
    headers: { 'X-Workbench': '1' },
    body: form,
  })
  if (!r.ok) {
    const msg = await r.json().catch(() => ({}))
    throw Error(msg.error || msg.detail || '本地服务异常 ' + r.status)
  }
  const files: Files = unzipSync(new Uint8Array(await r.arrayBuffer()))
  const meta = JSON.parse(strFromU8(files._manifest))
  delete files._manifest
  return { ...meta, files }
}
export function save(name: string, bytes: Uint8Array) {
  const el = document.createElement('a')
  el.download = name
  el.href = URL.createObjectURL(new Blob([new Uint8Array(bytes)]))
  el.click()
  setTimeout(() => URL.revokeObjectURL(el.href), 30000)
}
export function exportBundle(bundle: Bundle, metadata: boolean) {
  const files = { ...bundle.files }
  if (metadata)
    for (const key of ['stats', 'recipe'] as const) {
      let n = key + '.json'
      if (n in files) n = 'workbench-' + n
      files[n] = strToU8(JSON.stringify(bundle[key], null, 2))
    }
  save(
    Object.keys(bundle.files)
      .find((k) => k.endsWith('.json'))!
      .slice(0, -5) + '-export.zip',
    zipSync(files, { level: 1 }),
  )
}
export const size = (n: number) =>
  n >= 1048576 ? (n / 1048576).toFixed(2) + ' MiB' : n >= 1024 ? (n / 1024).toFixed(1) + ' KiB' : n + ' B'
export const dimensions = (s: Stats) =>
  [s.bounds.width, s.bounds.height].map((v) => +v.toFixed(3)).join(' × ')
export const sheets = (s: Stats) => s.textures.map((t) => t.width + ' × ' + t.height).join(' / ')
export const saving = (a: number, b: number) => (a ? (((a - b) / a) * 100).toFixed(1) : '0') + '%'
