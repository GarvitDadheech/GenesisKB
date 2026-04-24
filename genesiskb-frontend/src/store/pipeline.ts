import { create } from 'zustand'
import { immer } from 'zustand/middleware/immer'
import { submitPipeline } from '../lib/api'
import type { PipelineJob, RunRequest, WsMessage } from '../types'

interface PipelineState {
  jobs: Record<string, PipelineJob>
  isSubmitting: boolean
  submitVideo: (req: RunRequest) => Promise<void>
  subscribeToJob: (videoId: string) => void
  removeJob: (videoId: string) => void
  updateJobStatus: (videoId: string, msg: WsMessage) => void
}

const socketMap: Record<string, WebSocket> = {}

export const usePipelineStore = create<PipelineState>()(
  immer((set, get) => ({
    jobs: {},
    isSubmitting: false,

    submitVideo: async (req) => {
      set((s) => { s.isSubmitting = true })
      try {
        const res = await submitPipeline(req)
        set((s) => {
          s.jobs[res.video_id] = {
            videoId: res.video_id,
            title: res.title || res.video_id,
            status: 'queued',
            currentStep: 'queued',
            progress: 0,
            error: null,
            startedAt: new Date(),
          }
        })
        get().subscribeToJob(res.video_id)
      } finally {
        set((s) => { s.isSubmitting = false })
      }
    },

    subscribeToJob: (videoId) => {
      if (socketMap[videoId]) {
        socketMap[videoId].close()
      }
      const wsUrl = `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}/ws/pipeline/${videoId}`
      const ws = new WebSocket(wsUrl)
      socketMap[videoId] = ws

      ws.onmessage = (event) => {
        try {
          const msg: WsMessage = JSON.parse(event.data)
          get().updateJobStatus(videoId, msg)
        } catch {
          // ignore malformed messages
        }
      }

      ws.onerror = () => {
        set((s) => {
          if (s.jobs[videoId]) {
            s.jobs[videoId].error = 'WebSocket connection error'
          }
        })
      }

      ws.onclose = () => {
        delete socketMap[videoId]
      }
    },

    removeJob: (videoId) => {
      if (socketMap[videoId]) {
        socketMap[videoId].close()
        delete socketMap[videoId]
      }
      set((s) => {
        delete s.jobs[videoId]
      })
    },

    updateJobStatus: (videoId, msg) => {
      set((s) => {
        const job = s.jobs[videoId]
        if (!job) return
        job.currentStep = msg.step
        job.progress = msg.progress
        if (msg.step === 'done') {
          job.status = 'done'
          if (msg.title) job.title = msg.title
        } else if (msg.step === 'failed') {
          job.status = 'failed'
          job.error = msg.error || 'Pipeline failed'
        } else if (msg.step !== 'heartbeat') {
          job.status = msg.step as PipelineJob['status']
        }
      })
    },
  }))
)
