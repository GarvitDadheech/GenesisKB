import { clsx } from 'clsx'
import type { Provider } from '../types'

const PROVIDER_LABELS: Record<Provider, string> = {
  'openai-whisper': 'Whisper',
  'gemini-2.0-flash': 'Gemini',
  'sarvam-saaras-v3': 'Sarvam',
}

const PROVIDER_COLORS: Record<Provider, string> = {
  'openai-whisper': 'bg-green-900/40 text-green-300 border border-green-700/50',
  'gemini-2.0-flash': 'bg-blue-900/40 text-blue-300 border border-blue-700/50',
  'sarvam-saaras-v3': 'bg-purple-900/40 text-purple-300 border border-purple-700/50',
}

interface Props {
  provider: Provider | string
  size?: 'sm' | 'md'
}

export function ProviderBadge({ provider, size = 'md' }: Props) {
  const label = PROVIDER_LABELS[provider as Provider] || provider
  const colorClass = PROVIDER_COLORS[provider as Provider] || 'bg-zinc-800 text-zinc-300 border border-zinc-700'

  return (
    <span
      className={clsx(
        'inline-flex items-center rounded-full font-medium',
        colorClass,
        size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-xs'
      )}
    >
      {label}
    </span>
  )
}
