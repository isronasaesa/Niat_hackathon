import { useEffect, useState } from 'react'
import { History, ShieldCheck, Loader2 } from 'lucide-react'
import api from '../api/client'

export default function HistoryPage() {
  const [runs, setRuns] = useState([])
  const [logs, setLogs] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.get('/api/agent/runs'), api.get('/api/audit-logs')])
      .then(([runsRes, logsRes]) => {
        setRuns(runsRes.data.runs || [])
        setLogs(logsRes.data.logs || [])
      })
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <main className="max-w-5xl mx-auto px-4 py-12 flex items-center justify-center gap-2 text-slate-400 text-sm">
        <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
        Loading run history and audit trail...
      </main>
    )
  }

  return (
    <main className="max-w-6xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      <div>
        <h1 className="text-xl sm:text-2xl font-bold text-white">Run History &amp; Security Audit Log</h1>
        <p className="text-xs sm:text-sm text-slate-400">
          Every agent run, tool execution, and human approval or rejection decision is persisted in SQLite.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <History className="w-4 h-4 text-emerald-400" aria-hidden="true" />
            Recent Agent Runs ({runs.length})
          </h2>
          {runs.length === 0 ? (
            <p className="text-xs text-slate-400">No runs recorded yet. Launch an analysis in the Workbench.</p>
          ) : (
            <div className="space-y-2.5">
              {runs.map((run) => (
                <article key={run.id} className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-1.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-white truncate">{run.workspace_name}</span>
                    <span className="text-[11px] px-2 py-0.5 rounded-full bg-slate-800 text-emerald-300">
                      {run.status}
                    </span>
                  </div>
                  <p className="text-slate-300">{run.goal}</p>
                  <p className="text-[11px] text-slate-500">
                    {run.findings?.length || 0} {run.findings?.length === 1 ? 'finding' : 'findings'} •{' '}
                    {run.pending_actions?.length || 0}{' '}
                    {run.pending_actions?.length === 1 ? 'write proposal' : 'write proposals'} •{' '}
                    {new Date(run.created_at).toLocaleString()}
                  </p>
                </article>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-sky-400" aria-hidden="true" />
            Audit Trail ({logs.length})
          </h2>
          <div className="space-y-2 max-h-[540px] overflow-auto">
            {logs.map((log) => (
              <div key={log.id} className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <code className="text-sky-300 font-semibold">{log.event_type}</code>
                  <span className="text-[11px] text-slate-500">{new Date(log.created_at).toLocaleTimeString()}</span>
                </div>
                <pre className="text-[11px] text-slate-400 overflow-auto whitespace-pre-wrap">
                  {JSON.stringify(log.details)}
                </pre>
              </div>
            ))}
          </div>
        </section>
      </div>
    </main>
  )
}
