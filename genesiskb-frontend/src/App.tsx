import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom'
import { clsx } from 'clsx'
import { LayoutDashboard, BarChart3, FileText, Compass } from 'lucide-react'
import { Dashboard } from './pages/Dashboard'
import { Benchmark } from './pages/Benchmark'
import { Transcripts } from './pages/Transcripts'
import { Discovery } from './pages/Discovery'

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/benchmark', label: 'Benchmark', icon: BarChart3, end: false },
  { to: '/transcripts', label: 'Transcripts', icon: FileText, end: false },
  { to: '/discovery', label: 'Discovery', icon: Compass, end: false },
]

function Layout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-zinc-950 text-white flex">
      {/* Sidebar */}
      <aside className="w-56 flex-shrink-0 border-r border-zinc-800 flex flex-col">
        <div className="p-5 border-b border-zinc-800">
          <div className="flex items-center gap-2">
            <span className="text-2xl">₿</span>
            <div>
              <div className="text-sm font-bold text-white">GenesisKB</div>
              <div className="text-xs text-zinc-500">Eval Pipeline</div>
            </div>
          </div>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                clsx(
                  'flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-orange-500/15 text-orange-300 border border-orange-500/25'
                    : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/60'
                )
              }
            >
              <Icon className="w-4 h-4" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="p-4 border-t border-zinc-800">
          <div className="text-xs text-zinc-600 leading-relaxed">
            GenesisKB v1.0
            <br />
            <a
              href="https://github.com/genesis-kb/transcription_engine"
              target="_blank"
              rel="noopener noreferrer"
              className="text-zinc-500 hover:text-zinc-400"
            >
              GitHub ↗
            </a>
          </div>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        <div className="max-w-6xl mx-auto p-8">{children}</div>
      </main>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/benchmark" element={<Benchmark />} />
          <Route path="/transcripts" element={<Transcripts />} />
          <Route path="/discovery" element={<Discovery />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  )
}
