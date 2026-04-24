import axios from 'axios'
import { z } from 'zod'
import type {
  BenchmarkResult,
  Conference,
  RunRequest,
  VideoDetail,
  YouTubeVideo,
} from '../types'

const client = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

client.interceptors.response.use(
  (res) => res,
  (err) => {
    const msg = err.response?.data?.detail || err.message || 'Unknown error'
    return Promise.reject(new Error(msg))
  }
)

// ── Schemas ───────────────────────────────────────────────────────────────────
const RunResponseSchema = z.object({
  video_id: z.string(),
  title: z.string(),
  status: z.string(),
  message: z.string(),
})

// ── Pipeline ──────────────────────────────────────────────────────────────────
export async function submitPipeline(req: RunRequest) {
  const res = await client.post('/pipeline/run', req)
  return RunResponseSchema.parse(res.data)
}

export async function getPipelineStatus(videoId: string) {
  const res = await client.get(`/pipeline/status/${videoId}`)
  return res.data as { video_id: string; title: string; status: string; error_message: string | null }
}

// ── Transcripts ───────────────────────────────────────────────────────────────
export async function fetchTranscripts(params?: {
  conference?: string
  year?: number
  language?: string
  search?: string
  limit?: number
  offset?: number
}): Promise<VideoDetail[]> {
  const res = await client.get('/transcripts', { params })
  return res.data
}

export async function fetchTranscript(videoId: string): Promise<VideoDetail> {
  const res = await client.get(`/transcripts/${videoId}`)
  return res.data
}

// ── Benchmark ─────────────────────────────────────────────────────────────────
export async function fetchBenchmarkResults(): Promise<BenchmarkResult[]> {
  const res = await client.get('/benchmark/results')
  return res.data
}

// ── Discovery ─────────────────────────────────────────────────────────────────
export async function fetchConferences(params?: {
  min_relevance?: number
  refresh?: boolean
}): Promise<Conference[]> {
  const res = await client.get('/discovery/conferences', { params })
  return res.data
}

export async function searchYouTube(conference: string, maxResults = 20): Promise<YouTubeVideo[]> {
  const res = await client.get('/discovery/youtube-search', {
    params: { conference, max_results: maxResults },
  })
  return res.data
}

// ── Export ────────────────────────────────────────────────────────────────────
export function triggerCsvDownload() {
  const link = document.createElement('a')
  link.href = '/api/export/csv'
  link.download = 'genesis_kb_results.csv'
  link.click()
}
