import { useState } from 'react'
import { X } from 'lucide-react'
import { clsx } from 'clsx'
import type { VideoDetail } from '../types'
import { ProviderBadge } from './ProviderBadge'

type Tab = 'raw' | 'corrected' | 'summary'

interface Props {
  video: VideoDetail
  onClose: () => void
}

function AudienceBadge({ audience }: { audience: string }) {
  const colors: Record<string, string> = {
    beginner: 'bg-green-900/40 text-green-300 border border-green-700/50',
    intermediate: 'bg-yellow-900/40 text-yellow-300 border border-yellow-700/50',
    advanced: 'bg-red-900/40 text-red-300 border border-red-700/50',
  }
  return (
    <span className={clsx('px-2.5 py-1 rounded-full text-xs font-medium', colors[audience] || 'bg-zinc-800 text-zinc-300')}>
      {audience}
    </span>
  )
}

function RawTab({ video }: { video: VideoDetail }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      {video.transcripts.map((t) => (
        <div key={t.provider} className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <ProviderBadge provider={t.provider} />
            {t.wer !== null && (
              <span className="text-xs text-zinc-400">WER {t.wer.toFixed(3)}</span>
            )}
          </div>
          <div className="rounded-lg border border-zinc-700/50 bg-zinc-900/60 p-3 h-72 overflow-y-auto">
            <p className="text-xs text-zinc-300 leading-relaxed whitespace-pre-wrap">
              {t.raw_text || <span className="text-zinc-600 italic">No transcript</span>}
            </p>
          </div>
        </div>
      ))}
    </div>
  )
}

function CorrectedTab({ video }: { video: VideoDetail }) {
  const correctedTranscript = video.transcripts.find((t) => t.corrected_text)
  if (!correctedTranscript?.corrected_text) {
    return <div className="text-zinc-500 text-sm">No corrected transcript available yet.</div>
  }
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <span className="text-xs text-zinc-400">Corrected from:</span>
        <ProviderBadge provider={correctedTranscript.provider} size="sm" />
      </div>
      <div className="rounded-lg border border-zinc-700/50 bg-zinc-900/60 p-4 max-h-96 overflow-y-auto">
        <p className="text-sm text-zinc-200 leading-relaxed whitespace-pre-wrap">
          {correctedTranscript.corrected_text}
        </p>
      </div>
    </div>
  )
}

function SummaryTab({ video }: { video: VideoDetail }) {
  const s = video.summary
  if (!s) {
    return <div className="text-zinc-500 text-sm">No summary available yet.</div>
  }
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        {s.speaker_identified && (
          <div className="text-sm text-zinc-300">
            <span className="text-zinc-500">Speaker: </span>{s.speaker_identified}
          </div>
        )}
        <AudienceBadge audience={s.target_audience} />
      </div>

      <div className="rounded-lg border border-zinc-700/50 bg-zinc-900/60 p-4">
        <div className="text-xs text-zinc-400 mb-1 uppercase tracking-wider font-medium">Core Argument</div>
        <p className="text-sm text-zinc-200 leading-relaxed">{s.core_argument}</p>
      </div>

      <div>
        <div className="text-xs text-zinc-400 mb-2 uppercase tracking-wider font-medium">Key Points</div>
        <ul className="space-y-1">
          {s.key_points.map((point, i) => (
            <li key={i} className="text-sm text-zinc-300 flex gap-2">
              <span className="text-orange-400 flex-shrink-0 mt-0.5">•</span>
              <span>{point}</span>
            </li>
          ))}
        </ul>
      </div>

      {s.bitcoin_concepts.length > 0 && (
        <div>
          <div className="text-xs text-zinc-400 mb-2 uppercase tracking-wider font-medium">Bitcoin Concepts</div>
          <div className="flex flex-wrap gap-1.5">
            {s.bitcoin_concepts.map((c, i) => (
              <span key={i} className="px-2 py-0.5 rounded-md bg-orange-900/30 text-orange-300 text-xs border border-orange-700/30">
                {c}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export function TranscriptViewer({ video, onClose }: Props) {
  const [tab, setTab] = useState<Tab>('raw')
  const tabs: { id: Tab; label: string }[] = [
    { id: 'raw', label: 'Raw Transcripts' },
    { id: 'corrected', label: 'Corrected' },
    { id: 'summary', label: 'Summary' },
  ]

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
      <div className="w-full max-w-5xl bg-zinc-900 border border-zinc-700/50 rounded-2xl flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="flex items-start justify-between p-5 border-b border-zinc-700/50">
          <div className="flex-1 min-w-0 pr-4">
            <h2 className="text-lg font-semibold text-white truncate">{video.title}</h2>
            <div className="flex items-center gap-3 mt-1">
              {video.conference && (
                <span className="text-xs text-zinc-400">{video.conference}</span>
              )}
              {video.year > 0 && (
                <span className="text-xs text-zinc-400">{video.year}</span>
              )}
              <a
                href={video.youtube_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-orange-400 hover:text-orange-300"
              >
                YouTube ↗
              </a>
            </div>
          </div>
          <button onClick={onClose} className="text-zinc-500 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex gap-1 p-3 border-b border-zinc-700/50 bg-zinc-900/80">
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={clsx(
                'px-4 py-1.5 rounded-lg text-sm font-medium transition-colors',
                tab === t.id
                  ? 'bg-orange-500/20 text-orange-300 border border-orange-500/30'
                  : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800'
              )}
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-5">
          {tab === 'raw' && <RawTab video={video} />}
          {tab === 'corrected' && <CorrectedTab video={video} />}
          {tab === 'summary' && <SummaryTab video={video} />}
        </div>
      </div>
    </div>
  )
}
