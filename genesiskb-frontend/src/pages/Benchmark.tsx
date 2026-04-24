import { useEffect } from 'react'
import { Download } from 'lucide-react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'
import { useBenchmarkStore } from '../store/benchmark'
import { MetricsTable } from '../components/MetricsTable'
import type { ChartMetric, ProviderMetrics } from '../types'

const PROVIDER_COLORS = {
  'openai-whisper': '#4ade80',
  'gemini-2.0-flash': '#60a5fa',
  'sarvam-saaras-v3': '#c084fc',
}

const METRIC_KEYS: ChartMetric[] = ['WER', 'CER', 'MER']

function getMetricValue(p: ProviderMetrics, metric: ChartMetric): number | undefined {
  const v = metric === 'WER' ? p.wer : metric === 'CER' ? p.cer : p.mer
  return v ?? undefined
}

export function Benchmark() {
  const { results, isLoading, chartMetric, fetchResults, setChartMetric, exportCSV, error } =
    useBenchmarkStore()

  useEffect(() => {
    fetchResults()
  }, [fetchResults])

  const chartData = results.map((r) => {
    const row: Record<string, string | number | undefined> = {
      name: r.title.length > 20 ? r.title.slice(0, 20) + '…' : r.title,
    }
    const providerMap = Object.fromEntries(r.providers.map((p) => [p.provider, p]))
    row['Whisper'] = getMetricValue(providerMap['openai-whisper'], chartMetric)
    row['Gemini'] = getMetricValue(providerMap['gemini-2.0-flash'], chartMetric)
    row['Sarvam'] = getMetricValue(providerMap['sarvam-saaras-v3'], chartMetric)
    return row
  })

  return (
    <div className="space-y-8">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Benchmark</h1>
          <p className="text-zinc-400 mt-1 text-sm">
            WER / CER / MER comparison across all 3 STT providers
          </p>
        </div>
        <button
          onClick={exportCSV}
          className="flex items-center gap-2 bg-zinc-800 hover:bg-zinc-700 text-white px-4 py-2 rounded-lg text-sm border border-zinc-700/50 transition-colors"
        >
          <Download className="w-4 h-4" />
          Export CSV
        </button>
      </div>

      {/* Metric toggle */}
      <div className="flex gap-1">
        {METRIC_KEYS.map((m) => (
          <button
            key={m}
            onClick={() => setChartMetric(m)}
            className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-colors ${
              chartMetric === m
                ? 'bg-orange-500/20 text-orange-300 border border-orange-500/30'
                : 'text-zinc-400 hover:text-zinc-200 bg-zinc-800/50 border border-zinc-700/30'
            }`}
          >
            {m}
          </button>
        ))}
      </div>

      {isLoading && <div className="text-zinc-500 text-sm">Loading results...</div>}
      {error && <div className="text-red-400 text-sm">{error}</div>}

      {/* Chart */}
      {chartData.length > 0 && (
        <div className="rounded-xl border border-zinc-700/50 bg-zinc-900/60 p-5">
          <h2 className="text-sm font-semibold text-zinc-300 mb-4">
            {chartMetric} by Video (lower is better)
          </h2>
          <ResponsiveContainer width="100%" height={320}>
            <BarChart data={chartData} margin={{ top: 4, right: 16, left: 0, bottom: 60 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#3f3f46" />
              <XAxis
                dataKey="name"
                tick={{ fill: '#a1a1aa', fontSize: 11 }}
                angle={-40}
                textAnchor="end"
                interval={0}
              />
              <YAxis tick={{ fill: '#a1a1aa', fontSize: 11 }} domain={[0, 1]} />
              <Tooltip
                contentStyle={{ background: '#18181b', border: '1px solid #3f3f46', borderRadius: 8 }}
                labelStyle={{ color: '#fff' }}
                itemStyle={{ color: '#a1a1aa' }}
              />
              <Legend wrapperStyle={{ color: '#a1a1aa', paddingTop: '16px' }} />
              <Bar dataKey="Whisper" fill={PROVIDER_COLORS['openai-whisper']} radius={[3, 3, 0, 0]} />
              <Bar dataKey="Gemini" fill={PROVIDER_COLORS['gemini-2.0-flash']} radius={[3, 3, 0, 0]} />
              <Bar dataKey="Sarvam" fill={PROVIDER_COLORS['sarvam-saaras-v3']} radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Table */}
      <MetricsTable results={results} metric={chartMetric} />
    </div>
  )
}
