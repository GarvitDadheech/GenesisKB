import { clsx } from 'clsx'
import type { BenchmarkResult, ChartMetric, ProviderMetrics } from '../types'
import { ProviderBadge } from './ProviderBadge'

interface Props {
  results: BenchmarkResult[]
  metric: ChartMetric
}

function metricValue(p: ProviderMetrics, metric: ChartMetric): number | null {
  if (metric === 'WER') return p.wer
  if (metric === 'CER') return p.cer
  if (metric === 'MER') return p.mer
  return null
}

function cellColor(value: number | null, values: (number | null)[]): string {
  const valid = values.filter((v): v is number => v !== null)
  if (value === null || valid.length < 2) return ''
  const min = Math.min(...valid)
  const max = Math.max(...valid)
  if (value === min) return 'text-green-400 font-semibold'
  if (value === max) return 'text-red-400'
  return 'text-yellow-400'
}

export function MetricsTable({ results, metric }: Props) {
  if (results.length === 0) {
    return <div className="text-zinc-500 text-sm">No benchmark results yet.</div>
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-zinc-700/50">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-zinc-700/50 bg-zinc-900/60">
            <th className="text-left px-4 py-3 text-zinc-400 font-medium">Title</th>
            <th className="text-left px-4 py-3 text-zinc-400 font-medium">Conference</th>
            <th className="text-right px-4 py-3 text-zinc-400 font-medium">Whisper {metric}</th>
            <th className="text-right px-4 py-3 text-zinc-400 font-medium">Gemini {metric}</th>
            <th className="text-right px-4 py-3 text-zinc-400 font-medium">Sarvam {metric}</th>
            <th className="text-left px-4 py-3 text-zinc-400 font-medium">Best</th>
            <th className="text-center px-4 py-3 text-zinc-400 font-medium">Ref</th>
          </tr>
        </thead>
        <tbody>
          {results.map((row) => {
            const providerMap = Object.fromEntries(row.providers.map((p) => [p.provider, p]))
            const w = providerMap['openai-whisper']
            const g = providerMap['gemini-2.0-flash']
            const s = providerMap['sarvam-saaras-v3']
            const rowVals = [w, g, s].map((p) => (p ? metricValue(p, metric) : null))

            const fmt = (v: number | null) => (v !== null ? v.toFixed(3) : '—')

            return (
              <tr key={row.video_id} className="border-b border-zinc-800/50 hover:bg-zinc-800/30">
                <td className="px-4 py-3 text-white max-w-[220px] truncate">{row.title}</td>
                <td className="px-4 py-3 text-zinc-400 text-xs">{row.conference || '—'}</td>
                <td className={clsx('px-4 py-3 text-right tabular-nums', cellColor(w ? metricValue(w, metric) : null, rowVals))}>
                  {w ? fmt(metricValue(w, metric)) : '—'}
                </td>
                <td className={clsx('px-4 py-3 text-right tabular-nums', cellColor(g ? metricValue(g, metric) : null, rowVals))}>
                  {g ? fmt(metricValue(g, metric)) : '—'}
                </td>
                <td className={clsx('px-4 py-3 text-right tabular-nums', cellColor(s ? metricValue(s, metric) : null, rowVals))}>
                  {s ? fmt(metricValue(s, metric)) : '—'}
                </td>
                <td className="px-4 py-3">
                  {row.best_provider && (
                    <ProviderBadge provider={row.best_provider} size="sm" />
                  )}
                </td>
                <td className="px-4 py-3 text-center">
                  {row.has_reference ? (
                    <span className="text-green-400 text-xs">✓</span>
                  ) : (
                    <span className="text-zinc-600 text-xs">—</span>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
