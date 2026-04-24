import { clsx } from 'clsx'
import type { ReactNode } from 'react'

interface Props {
  label: string
  value: string | number
  sub?: string
  icon?: ReactNode
  accent?: boolean
}

export function StatCard({ label, value, sub, icon, accent }: Props) {
  return (
    <div
      className={clsx(
        'rounded-xl border p-5 flex flex-col gap-2',
        accent
          ? 'border-orange-500/40 bg-orange-500/5'
          : 'border-zinc-700/50 bg-zinc-900/60'
      )}
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-zinc-400 uppercase tracking-wider">
          {label}
        </span>
        {icon && (
          <span className={clsx('text-lg', accent ? 'text-orange-400' : 'text-zinc-500')}>
            {icon}
          </span>
        )}
      </div>
      <div className={clsx('text-3xl font-bold tabular-nums', accent ? 'text-orange-400' : 'text-white')}>
        {value}
      </div>
      {sub && <div className="text-xs text-zinc-500">{sub}</div>}
    </div>
  )
}
