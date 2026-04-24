import { useEffect, useState } from 'react'
import { RefreshCw, Search, ExternalLink, Plus, Loader2 } from 'lucide-react'
import { useDiscoveryStore } from '../store/discovery'
import { usePipelineStore } from '../store/pipeline'
import { useNavigate } from 'react-router-dom'
import type { Conference } from '../types'

function RelevanceBadge({ score }: { score: number }) {
  const color =
    score >= 4 ? 'text-green-400 bg-green-900/30 border-green-700/40' :
    score >= 2 ? 'text-orange-400 bg-orange-900/30 border-orange-700/40' :
    score >= 0 ? 'text-zinc-400 bg-zinc-800/60 border-zinc-700/40' :
    'text-red-400 bg-red-900/20 border-red-700/30'
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium border ${color}`}>
      {score > 0 ? '+' : ''}{score}
    </span>
  )
}

export function Discovery() {
  const {
    conferences,
    videoResults,
    isLoading,
    searchingFor,
    fetchConferences,
    searchYouTube,
  } = useDiscoveryStore()
  const { submitVideo } = usePipelineStore()
  const navigate = useNavigate()

  const [addingUrl, setAddingUrl] = useState<string | null>(null)

  useEffect(() => {
    if (conferences.length === 0) fetchConferences()
  }, [conferences.length, fetchConferences])

  const handleAddToPipeline = async (url: string, conferenceName?: string) => {
    setAddingUrl(url)
    try {
      await submitVideo({ url, conference: conferenceName || '' })
      navigate('/')
    } catch {
      // error handled in store
    } finally {
      setAddingUrl(null)
    }
  }

  return (
    <div className="space-y-8">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Discovery</h1>
          <p className="text-zinc-400 mt-1 text-sm">
            Bitcoin conference radar — scored by topic relevance
          </p>
        </div>
        <button
          onClick={() => fetchConferences(true)}
          disabled={isLoading}
          className="flex items-center gap-2 bg-zinc-800 hover:bg-zinc-700 text-white px-4 py-2 rounded-lg text-sm border border-zinc-700/50 transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {isLoading && (
        <div className="flex items-center gap-2 text-zinc-500 text-sm">
          <Loader2 className="w-4 h-4 animate-spin" /> Scraping coinpedia.org...
        </div>
      )}

      {conferences.length === 0 && !isLoading && (
        <div className="text-zinc-600 text-sm">
          No conferences found. Click Refresh to scrape coinpedia.org.
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {conferences.map((conf) => (
          <ConferenceCard
            key={conf.id}
            conf={conf}
            videoResults={videoResults[conf.name] || null}
            searchingFor={searchingFor}
            onSearch={() => searchYouTube(conf.name)}
            onAddToPipeline={(url) => handleAddToPipeline(url, conf.name)}
            addingUrl={addingUrl}
          />
        ))}
      </div>
    </div>
  )
}

interface ConferenceCardProps {
  conf: Conference
  videoResults: ReturnType<typeof useDiscoveryStore.getState>['videoResults'][string] | null
  searchingFor: string | null
  onSearch: () => void
  onAddToPipeline: (url: string) => void
  addingUrl: string | null
}

function ConferenceCard({
  conf,
  videoResults,
  searchingFor,
  onSearch,
  onAddToPipeline,
  addingUrl,
}: ConferenceCardProps) {
  const isSearching = searchingFor === conf.name

  return (
    <div className="rounded-xl border border-zinc-700/50 bg-zinc-900/60 p-4 flex flex-col gap-3">
      <div className="flex items-start justify-between">
        <div className="flex-1 min-w-0 pr-3">
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className="text-sm font-semibold text-white">{conf.name}</h3>
            <RelevanceBadge score={conf.relevance_score} />
          </div>
          {conf.date && <div className="text-xs text-zinc-500 mt-0.5">{conf.date}</div>}
          {conf.location && <div className="text-xs text-zinc-500">{conf.location}</div>}
        </div>
        {conf.website_url && (
          <a
            href={conf.website_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-zinc-500 hover:text-zinc-300"
          >
            <ExternalLink className="w-4 h-4" />
          </a>
        )}
      </div>

      <button
        onClick={onSearch}
        disabled={isSearching}
        className="flex items-center gap-2 text-xs text-orange-400 hover:text-orange-300 disabled:opacity-50"
      >
        {isSearching ? (
          <Loader2 className="w-3 h-3 animate-spin" />
        ) : (
          <Search className="w-3 h-3" />
        )}
        {isSearching ? 'Searching YouTube...' : 'Find Talks on YouTube'}
      </button>

      {/* Video results */}
      {videoResults && videoResults.length > 0 && (
        <div className="space-y-2 pt-1 border-t border-zinc-700/30">
          {videoResults.slice(0, 5).map((v) => (
            <div key={v.video_id} className="flex items-start justify-between gap-2">
              <div className="flex-1 min-w-0">
                <p className="text-xs text-zinc-300 line-clamp-1">{v.title}</p>
                <p className="text-xs text-zinc-600">{v.channel}</p>
              </div>
              <button
                onClick={() => onAddToPipeline(v.url)}
                disabled={addingUrl === v.url}
                title="Add to pipeline"
                className="flex-shrink-0 flex items-center gap-1 text-xs bg-orange-500/20 text-orange-300 hover:bg-orange-500/30 px-2 py-1 rounded-md border border-orange-500/30 disabled:opacity-50 transition-colors"
              >
                {addingUrl === v.url ? (
                  <Loader2 className="w-3 h-3 animate-spin" />
                ) : (
                  <Plus className="w-3 h-3" />
                )}
                Add
              </button>
            </div>
          ))}
        </div>
      )}

      {videoResults && videoResults.length === 0 && (
        <p className="text-xs text-zinc-600">No long-form videos found.</p>
      )}
    </div>
  )
}
