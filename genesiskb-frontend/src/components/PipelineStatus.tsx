import { clsx } from 'clsx'
import { X, Loader2, CheckCircle, XCircle } from 'lucide-react'
import { usePipelineStore } from '../store/pipeline'
import type { PipelineJob } from '../types'

const STEP_LABELS: Record<string, string> = {
  queued: 'Queued',
  downloading: 'Downloading audio',
  transcribing: 'Transcribing',
  correcting: 'Correcting',
  summarizing: 'Summarizing',
  evaluating: 'Evaluating',
  done: 'Complete',
  failed: 'Failed',
}

function JobCard({ job }: { job: PipelineJob }) {
  const removeJob = usePipelineStore((s) => s.removeJob)

  const isDone = job.status === 'done'
  const isFailed = job.status === 'failed'
  const isActive = !isDone && !isFailed

  return (
    <div
      className={clsx(
        'rounded-lg border p-4 relative',
        isDone && 'border-green-700/50 bg-green-900/10',
        isFailed && 'border-red-700/50 bg-red-900/10',
        isActive && 'border-orange-500/30 bg-orange-500/5'
      )}
    >
      <button
        onClick={() => removeJob(job.videoId)}
        className="absolute top-2 right-2 text-zinc-500 hover:text-zinc-300"
      >
        <X className="w-3.5 h-3.5" />
      </button>

      <div className="flex items-start gap-3">
        <div className="mt-0.5">
          {isActive && <Loader2 className="w-4 h-4 text-orange-400 animate-spin" />}
          {isDone && <CheckCircle className="w-4 h-4 text-green-400" />}
          {isFailed && <XCircle className="w-4 h-4 text-red-400" />}
        </div>
        <div className="flex-1 min-w-0 pr-4">
          <div className="text-sm font-medium text-white truncate">{job.title}</div>
          <div className="text-xs text-zinc-400 mt-0.5">
            {STEP_LABELS[job.currentStep] || job.currentStep}
          </div>

          {isActive && (
            <div className="mt-2 h-1.5 rounded-full bg-zinc-700 overflow-hidden">
              <div
                className="h-full bg-orange-500 rounded-full transition-all duration-500"
                style={{ width: `${job.progress}%` }}
              />
            </div>
          )}

          {isFailed && job.error && (
            <div className="mt-1 text-xs text-red-400 truncate">{job.error}</div>
          )}
        </div>
      </div>
    </div>
  )
}

export function PipelineStatus() {
  const jobs = usePipelineStore((s) => s.jobs)
  const jobList = Object.values(jobs)

  if (jobList.length === 0) return null

  return (
    <div className="space-y-2">
      {jobList.map((job) => (
        <JobCard key={job.videoId} job={job} />
      ))}
    </div>
  )
}
