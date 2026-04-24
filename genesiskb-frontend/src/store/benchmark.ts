import { create } from 'zustand'
import { immer } from 'zustand/middleware/immer'
import { fetchBenchmarkResults, triggerCsvDownload } from '../lib/api'
import type { BenchmarkResult, ChartMetric } from '../types'

interface BenchmarkState {
  results: BenchmarkResult[]
  isLoading: boolean
  chartMetric: ChartMetric
  error: string | null
  fetchResults: () => Promise<void>
  setChartMetric: (m: ChartMetric) => void
  exportCSV: () => void
}

export const useBenchmarkStore = create<BenchmarkState>()(
  immer((set) => ({
    results: [],
    isLoading: false,
    chartMetric: 'WER',
    error: null,

    fetchResults: async () => {
      set((s) => { s.isLoading = true; s.error = null })
      try {
        const data = await fetchBenchmarkResults()
        set((s) => { s.results = data })
      } catch (e: unknown) {
        set((s) => { s.error = e instanceof Error ? e.message : 'Failed to load benchmark results' })
      } finally {
        set((s) => { s.isLoading = false })
      }
    },

    setChartMetric: (m) => {
      set((s) => { s.chartMetric = m })
    },

    exportCSV: () => {
      triggerCsvDownload()
    },
  }))
)
