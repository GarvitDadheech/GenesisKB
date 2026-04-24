import { create } from 'zustand'
import { immer } from 'zustand/middleware/immer'
import { fetchConferences, searchYouTube } from '../lib/api'
import type { Conference, YouTubeVideo } from '../types'

interface DiscoveryState {
  conferences: Conference[]
  videoResults: Record<string, YouTubeVideo[]>
  isLoading: boolean
  searchingFor: string | null
  error: string | null
  fetchConferences: (refresh?: boolean) => Promise<void>
  searchYouTube: (conferenceName: string) => Promise<void>
  addToPipeline: (url: string, conferenceName?: string) => void
}

export const useDiscoveryStore = create<DiscoveryState>()(
  immer((set) => ({
    conferences: [],
    videoResults: {},
    isLoading: false,
    searchingFor: null,
    error: null,

    fetchConferences: async (refresh = false) => {
      set((s) => { s.isLoading = true; s.error = null })
      try {
        const data = await fetchConferences({ refresh })
        set((s) => { s.conferences = data })
      } catch (e: unknown) {
        set((s) => { s.error = e instanceof Error ? e.message : 'Failed to load conferences' })
      } finally {
        set((s) => { s.isLoading = false })
      }
    },

    searchYouTube: async (conferenceName) => {
      set((s) => { s.searchingFor = conferenceName })
      try {
        const videos = await searchYouTube(conferenceName)
        set((s) => { s.videoResults[conferenceName] = videos })
      } catch (e: unknown) {
        set((s) => { s.error = e instanceof Error ? e.message : 'YouTube search failed' })
      } finally {
        set((s) => { s.searchingFor = null })
      }
    },

    addToPipeline: (url, conferenceName) => {
      // Import lazily to avoid circular dependency
      import('../store/pipeline').then(({ usePipelineStore }) => {
        usePipelineStore.getState().submitVideo({
          url,
          conference: conferenceName || '',
        })
      })
    },
  }))
)
