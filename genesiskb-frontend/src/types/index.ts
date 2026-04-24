export type VideoStatus =
  | 'queued'
  | 'downloading'
  | 'transcribing'
  | 'correcting'
  | 'summarizing'
  | 'evaluating'
  | 'done'
  | 'failed'

export type Provider = 'openai-whisper' | 'gemini-2.0-flash' | 'sarvam-saaras-v3'
export type TargetAudience = 'beginner' | 'intermediate' | 'advanced'
export type ChartMetric = 'WER' | 'CER' | 'MER'

export interface TranscriptRecord {
  id: number
  video_id: string
  video_title: string
  video_url: string
  conference: string
  year: number
  language: string
  provider: Provider
  raw_text: string
  corrected_text: string | null
  wer: number | null
  cer: number | null
  mer: number | null
  wil: number | null
  processing_time_seconds: number
  cost_usd: number | null
}

export interface SummaryData {
  speaker_identified: string | null
  core_argument: string
  key_points: string[]
  bitcoin_concepts: string[]
  target_audience: TargetAudience
}

export interface VideoDetail {
  video_id: string
  title: string
  youtube_url: string
  conference: string
  year: number
  language: string
  status: VideoStatus
  duration_seconds: number
  transcripts: TranscriptRecord[]
  summary: SummaryData | null
}

export interface ProviderMetrics {
  provider: Provider
  wer: number | null
  cer: number | null
  mer: number | null
  wil: number | null
  processing_time_seconds: number
  cost_usd: number | null
}

export interface BenchmarkResult {
  video_id: string
  title: string
  conference: string
  year: number
  language: string
  duration_seconds: number
  has_reference: boolean
  providers: ProviderMetrics[]
  best_provider: string | null
}

export interface Conference {
  id: number
  name: string
  date: string
  location: string
  website_url: string
  relevance_score: number
}

export interface YouTubeVideo {
  title: string
  video_id: string
  url: string
  duration: string
  duration_seconds: number
  channel: string
  description: string
}

export interface PipelineJob {
  videoId: string
  title: string
  status: VideoStatus | 'pending'
  currentStep: string
  progress: number
  error: string | null
  startedAt: Date
}

export interface RunRequest {
  url: string
  conference?: string
  year?: number
  language?: string
}

export interface WsMessage {
  step: string
  progress: number
  provider?: string
  metrics?: Record<string, { wer: number | null; cer: number | null }>
  best_provider?: string
  title?: string
  error?: string
}

export interface TranscriptFilters {
  conference: string
  year: string
  language: string
  provider: string
}
