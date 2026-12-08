import { Link, useLocation } from 'react-router-dom'
import { ShieldCheck, History, Info, LogOut, Sparkles, AlertTriangle } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function Navbar() {
  const { user, health, logout } = useAuth()
  const location = useLocation()

  const navLinkClass = (path) =>
    `inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium whitespace-nowrap transition-colors ${
      location.pathname === path
        ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
        : 'text-slate-300 hover:text-white hover:bg-slate-800'
    }`

  return (
    <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur sticky top-0 z-20">
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-4 min-w-0">
          <Link to="/" className="flex items-center gap-2.5 text-white font-semibold tracking-tight shrink-0">
            <span className="w-9 h-9 rounded-lg bg-emerald-500/15 border border-emerald-500/40 flex items-center justify-center text-emerald-400">
              <ShieldCheck className="w-5 h-5" aria-hidden="true" />
            </span>
            <span className="text-base sm:text-lg">CodeGuard AI</span>
          </Link>

          {user && (
            <nav aria-label="Primary" className="hidden sm:flex items-center gap-1">
              <Link to="/" className={navLinkClass('/')}>
                <Sparkles className="w-4 h-4" aria-hidden="true" />
                Workbench
              </Link>
              <Link to="/history" className={navLinkClass('/history')}>
                <History className="w-4 h-4" aria-hidden="true" />
                Runs &amp; Audit
              </Link>
              <Link to="/about" className={navLinkClass('/about')}>
                <Info className="w-4 h-4" aria-hidden="true" />
                Architecture
              </Link>
            </nav>
          )}
        </div>

        <div className="flex items-center gap-3 shrink-0">
          {health && (
            <span
              className={`hidden lg:inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border ${
                health.gemini_configured
                  ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                  : 'bg-amber-500/10 text-amber-300 border-amber-500/30'
              }`}
            >
              {health.gemini_configured ? (
                <>
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                  {health.model} ready
                </>
              ) : (
                <>
                  <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" />
                  Add GEMINI_API_KEY in backend/.env
                </>
              )}
            </span>
          )}

          {user && (
            <div className="flex items-center gap-2.5">
              <span className="hidden lg:inline text-xs text-slate-400">
                Signed in as <strong className="text-slate-200">{user.name}</strong>
              </span>
              <button
                type="button"
                onClick={logout}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 cursor-pointer"
              >
                <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
                Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
