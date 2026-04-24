import { useEffect } from 'react'
import { Search, X } from 'lucide-react'
import { useTranscriptStore } from '../store/transcripts'
import { TranscriptViewer } from '../components/TranscriptViewer'
import { ProviderBadge } from '../components/ProviderBadge'
import type { VideoDetail } from '../types'

export function Transcripts() {
  const {
    fetchTranscripts,
    filteredTranscripts,
    isLoading,
    error,
    filters,
    searchQuery,
    setFilter,
    clearFilters,
    setSearchQuery,
    setSelectedTranscript,
    selectedTranscript,
    transcripts,
  } = useTranscriptStore()

  useEffect(() => {
    fetchTranscripts()
  }, [fetchTranscripts])

  const shown = filteredTranscripts()

  const conferences = [...new Set(transcripts.map((v) => v.conference).filter(Boolean))]
  const years = [...new Set(transcripts.map((v) => String(v.year)).filter((y) => y !== '0'))].sort().reverse()
  const languages = [...new Set(transcripts.map((v) => v.language).filter(Boolean))]

  const hasFilters =
    filters.conference || filters.year || filters.language || filters.provider || searchQuery

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Transcripts</h1>
        <p className="text-zinc-400 mt-1 text-sm">All processed videos with multi-provider transcripts</p>
      </div>

      {/* Search + Filters */}
      <div className="space-y-3">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-500" />
          <input
            type="text"
            placeholder="Search by title..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full bg-zinc-800 border border-zinc-700 rounded-lg pl-10 pr-4 py-2.5 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-orange-500 transition-colors"
          />
        </div>

        <div className="flex flex-wrap gap-2">
          <select
            value={filters.conference}
            onChange={(e) => setFilter('conference', e.target.value)}
            className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-orange-500"
          >
            <option value="">All Conferences</option>
            {conferences.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>

          <select
            value={filters.year}
            onChange={(e) => setFilter('year', e.target.value)}
            className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-orange-500"
          >
            <option value="">All Years</option>
            {years.map((y) => <option key={y} value={y}>{y}</option>)}
          </select>

          <select
            value={filters.language}
            onChange={(e) => setFilter('language', e.target.value)}
            className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-orange-500"
          >
            <option value="">All Languages</option>
            {languages.map((l) => <option key={l} value={l}>{l.toUpperCase()}</option>)}
          </select>

          {hasFilters && (
            <button
              onClick={clearFilters}
              className="flex items-center gap-1 text-xs text-zinc-400 hover:text-zinc-200 px-2 py-1.5"
            >
              <X className="w-3 h-3" /> Clear
            </button>
          )}
        </div>
      </div>

      {isLoading && <div className="text-zinc-500 text-sm">Loading transcripts...</div>}
      {error && <div className="text-red-400 text-sm">{error}</div>}

      {/* Video grid */}
      {shown.length === 0 && !isLoading ? (
        <div className="text-zinc-600 text-sm">
          {transcripts.length === 0 ? 'No transcripts yet.' : 'No results match your filters.'}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {shown.map((v) => (
            <VideoCard key={v.video_id} video={v} onOpen={setSelectedTranscript} />
          ))}
        </div>
      )}

      {selectedTranscript && (
        <TranscriptViewer
          video={selectedTranscript}
          onClose={() => setSelectedTranscript(null)}
        />
      )}
    </div>
  )
}

function VideoCard({ video, onOpen }: { video: VideoDetail; onOpen: (v: VideoDetail) => void }) {
  const bestWer = (() => {
    const wers = video.transcripts.filter((t) => t.wer !== null).map((t) => t.wer!)
    return wers.length ? Math.min(...wers).toFixed(3) : null
  })()

  return (
    <div
      onClick={() => onOpen(video)}
      className="rounded-xl border border-zinc-700/50 bg-zinc-900/60 p-4 cursor-pointer hover:border-orange-500/40 hover:bg-orange-500/5 transition-all"
    >
      <div className="flex flex-wrap gap-1 mb-3">
        {video.transcripts.map((t) => (
          <ProviderBadge key={t.provider} provider={t.provider} size="sm" />
        ))}
      </div>
      <h3 className="text-sm font-medium text-white leading-snug line-clamp-2">{video.title}</h3>
      <div className="flex items-center gap-3 mt-2">
        {video.conference && (
          <span className="text-xs text-zinc-500">{video.conference}</span>
        )}
        {video.year > 0 && (
          <span className="text-xs text-zinc-500">{video.year}</span>
        )}
        <span className="text-xs text-zinc-600 uppercase">{video.language}</span>
      </div>
      {bestWer && (
        <div className="mt-2 text-xs text-green-400">
          Best WER: <span className="font-mono">{bestWer}</span>
        </div>
      )}
      {video.summary && (
        <p className="mt-2 text-xs text-zinc-500 line-clamp-2">{video.summary.core_argument}</p>
      )}
    </div>
  )
}
