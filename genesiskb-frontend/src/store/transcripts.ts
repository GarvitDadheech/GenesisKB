import { create } from 'zustand'
import { immer } from 'zustand/middleware/immer'
import { fetchTranscripts } from '../lib/api'
import type { TranscriptFilters, VideoDetail } from '../types'

interface TranscriptState {
  transcripts: VideoDetail[]
  selectedTranscript: VideoDetail | null
  filters: TranscriptFilters
  searchQuery: string
  isLoading: boolean
  error: string | null
  fetchTranscripts: () => Promise<void>
  setSelectedTranscript: (t: VideoDetail | null) => void
  setFilter: (key: keyof TranscriptFilters, value: string) => void
  clearFilters: () => void
  setSearchQuery: (q: string) => void
  filteredTranscripts: () => VideoDetail[]
}

const defaultFilters: TranscriptFilters = {
  conference: '',
  year: '',
  language: '',
  provider: '',
}

export const useTranscriptStore = create<TranscriptState>()(
  immer((set, get) => ({
    transcripts: [],
    selectedTranscript: null,
    filters: { ...defaultFilters },
    searchQuery: '',
    isLoading: false,
    error: null,

    fetchTranscripts: async () => {
      set((s) => { s.isLoading = true; s.error = null })
      try {
        const data = await fetchTranscripts()
        set((s) => { s.transcripts = data })
      } catch (e: unknown) {
        set((s) => { s.error = e instanceof Error ? e.message : 'Failed to load transcripts' })
      } finally {
        set((s) => { s.isLoading = false })
      }
    },

    setSelectedTranscript: (t) => {
      set((s) => { s.selectedTranscript = t })
    },

    setFilter: (key, value) => {
      set((s) => { s.filters[key] = value })
    },

    clearFilters: () => {
      set((s) => { s.filters = { ...defaultFilters }; s.searchQuery = '' })
    },

    setSearchQuery: (q) => {
      set((s) => { s.searchQuery = q })
    },

    filteredTranscripts: () => {
      const { transcripts, filters, searchQuery } = get()
      return transcripts.filter((v) => {
        if (filters.conference && v.conference !== filters.conference) return false
        if (filters.year && String(v.year) !== filters.year) return false
        if (filters.language && v.language !== filters.language) return false
        if (filters.provider && !v.transcripts.some((t) => t.provider === filters.provider)) return false
        if (searchQuery && !v.title.toLowerCase().includes(searchQuery.toLowerCase())) return false
        return true
      })
    },
  }))
)
