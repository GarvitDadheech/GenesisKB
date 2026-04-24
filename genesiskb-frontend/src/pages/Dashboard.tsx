import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { Video, BarChart3, Globe, Calendar } from 'lucide-react'
import { usePipelineStore } from '../store/pipeline'
import { useTranscriptStore } from '../store/transcripts'
import { StatCard } from '../components/StatCard'
import { PipelineStatus } from '../components/PipelineStatus'

export function Dashboard() {
  const [urlInput, setUrlInput] = useState('')
  const [conference, setConference] = useState('')
  const [year, setYear] = useState('')
  const [language, setLanguage] = useState('en')
  const [submitError, setSubmitError] = useState('')

  const { submitVideo, isSubmitting } = usePipelineStore()
  const { transcripts, fetchTranscripts, isLoading } = useTranscriptStore()

  useEffect(() => {
    fetchTranscripts()
  }, [fetchTranscripts])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitError('')
    if (!urlInput.trim()) return
    try {
      await submitVideo({
        url: urlInput.trim(),
        conference: conference.trim(),
        year: year ? parseInt(year) : 0,
        language: language || 'en',
      })
      setUrlInput('')
      setConference('')
      setYear('')
    } catch (e: unknown) {
      setSubmitError(e instanceof Error ? e.message : 'Failed to submit')
    }
  }

  const done = transcripts.filter((v) => v.status === 'done')
  const avgWer = (() => {
    const wers: number[] = []
    done.forEach((v) => v.transcripts.forEach((t) => {
      if (t.wer !== null) wers.push(t.wer)
    }))
    if (!wers.length) return null
    return (wers.reduce((a, b) => a + b, 0) / wers.length).toFixed(3)
  })()
  const langs = new Set(done.map((v) => v.language)).size
  const confs = new Set(done.map((v) => v.conference).filter(Boolean)).size

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white">Dashboard</h1>
        <p className="text-zinc-400 mt-1 text-sm">
          Bitcoin conference knowledge base — STT evaluation pipeline
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Total Videos" value={done.length} icon={<Video />} accent />
        <StatCard
          label="Avg WER (best)"
          value={avgWer ?? '—'}
          sub="lower is better"
          icon={<BarChart3 />}
        />
        <StatCard label="Languages" value={langs || '—'} icon={<Globe />} />
        <StatCard label="Conferences" value={confs || '—'} icon={<Calendar />} />
      </div>

      {/* URL Input */}
      <div className="rounded-xl border border-zinc-700/50 bg-zinc-900/60 p-5">
        <h2 className="text-sm font-semibold text-white mb-4">Add YouTube Video</h2>
        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <input
              type="url"
              placeholder="https://www.youtube.com/watch?v=..."
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              className="w-full bg-zinc-800 border border-zinc-700 rounded-lg px-4 py-2.5 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-orange-500 transition-colors"
            />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <input
              type="text"
              placeholder="Conference (optional)"
              value={conference}
              onChange={(e) => setConference(e.target.value)}
              className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-orange-500 transition-colors"
            />
            <input
              type="number"
              placeholder="Year"
              value={year}
              onChange={(e) => setYear(e.target.value)}
              className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-orange-500 transition-colors"
            />
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-orange-500 transition-colors"
            >
              <option value="en">English</option>
              <option value="hi">Hindi</option>
              <option value="es">Spanish</option>
              <option value="fr">French</option>
              <option value="de">German</option>
              <option value="ta">Tamil</option>
              <option value="kn">Kannada</option>
            </select>
          </div>
          {submitError && (
            <p className="text-red-400 text-xs">{submitError}</p>
          )}
          <button
            type="submit"
            disabled={isSubmitting || !urlInput.trim()}
            className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 disabled:cursor-not-allowed text-white font-medium py-2.5 rounded-lg text-sm transition-colors"
          >
            {isSubmitting ? 'Starting...' : 'Run Evaluation Pipeline'}
          </button>
        </form>
      </div>

      {/* Active jobs */}
      <div>
        <h2 className="text-sm font-semibold text-white mb-3">Active Jobs</h2>
        <PipelineStatus />
      </div>

      {/* Recent transcripts */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold text-white">Recent Videos</h2>
          <Link to="/transcripts" className="text-xs text-orange-400 hover:text-orange-300">
            View all →
          </Link>
        </div>
        {isLoading ? (
          <div className="text-zinc-500 text-sm">Loading...</div>
        ) : done.length === 0 ? (
          <div className="text-zinc-600 text-sm">No videos processed yet. Add a URL above.</div>
        ) : (
          <div className="rounded-xl border border-zinc-700/50 overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-zinc-900/60 border-b border-zinc-700/50">
                  <th className="text-left px-4 py-3 text-zinc-400 font-medium">Title</th>
                  <th className="text-left px-4 py-3 text-zinc-400 font-medium">Conference</th>
                  <th className="text-right px-4 py-3 text-zinc-400 font-medium">Best WER</th>
                  <th className="text-left px-4 py-3 text-zinc-400 font-medium">Language</th>
                </tr>
              </thead>
              <tbody>
                {done.slice(0, 5).map((v) => {
                  const wers = v.transcripts.filter((t) => t.wer !== null).map((t) => t.wer!)
                  const bestWer = wers.length ? Math.min(...wers).toFixed(3) : '—'
                  return (
                    <tr key={v.video_id} className="border-b border-zinc-800/50">
                      <td className="px-4 py-3 text-white max-w-[260px] truncate">{v.title}</td>
                      <td className="px-4 py-3 text-zinc-400 text-xs">{v.conference || '—'}</td>
                      <td className="px-4 py-3 text-right tabular-nums text-green-400">{bestWer}</td>
                      <td className="px-4 py-3 text-zinc-400 uppercase text-xs">{v.language}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
