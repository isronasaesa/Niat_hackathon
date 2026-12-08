import { useState } from 'react'
import { AlertOctagon, Bug, FileCheck2, BookOpen, MapPin, Wrench, EyeOff, FileText } from 'lucide-react'
import api from '../api/client'

const SEVERITY_STYLES = {
  critical: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
  high: 'bg-orange-500/15 text-orange-300 border-orange-500/40',
  medium: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
  low: 'bg-sky-500/15 text-sky-300 border-sky-500/40',
  info: 'bg-slate-700/40 text-slate-300 border-slate-600',
}

function CategoryIcon({ category }) {
  if (category === 'security') return <AlertOctagon className="w-4 h-4 text-rose-400" aria-hidden="true" />
  if (category === 'test') return <FileCheck2 className="w-4 h-4 text-emerald-400" aria-hidden="true" />
  if (category === 'documentation') return <BookOpen className="w-4 h-4 text-sky-400" aria-hidden="true" />
  return <Bug className="w-4 h-4 text-amber-400" aria-hidden="true" />
}

export default function FindingsPanel({
  run,
  running,
  onJumpToEvidence,
  onFixFinding,
  onFindingDismissed,
}) {
  const [filter, setFilter] = useState('all')
  const [showDismissed, setShowDismissed] = useState(false)
  const [dismissBusyId, setDismissBusyId] = useState('')

  if (!run) return null

  const findings = run.findings || []
  const dismissedMap = run.dismissed_findings || {}

  const filtered = findings.filter((item) => {
    const isDismissed = Boolean(dismissedMap[item.id])
    if (!showDismissed && isDismissed) return false
    if (filter === 'all') return true
    if (['critical', 'high', 'medium'].includes(filter)) return item.severity === filter
    return item.category === filter
  })

  const handleDismiss = async (finding, reason) => {
    setDismissBusyId(finding.id)
    try {
      await api.post(`/api/agent/runs/${run.id}/findings/dismiss`, {
        finding_id: finding.id,
        finding_title: finding.title,
        reason,
      })
      if (onFindingDismissed) await onFindingDismissed()
    } finally {
      setDismissBusyId('')
    }
  }

  const handleExportReport = async () => {
    const res = await api.get(`/api/agent/runs/${run.id}/export-report`, { responseType: 'blob' })
    const url = window.URL.createObjectURL(res.data)
    const link = document.createElement('a')
    link.href = url
    link.download = `codeguard-report-${run.id.slice(0, 8)}.md`
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  }

  const pillClass = (key) =>
    `px-2.5 py-1 rounded-md text-[11px] font-medium cursor-pointer transition-colors ${
      filter === key
        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
        : 'bg-slate-800/80 text-slate-300 border border-slate-700/70 hover:bg-slate-800'
    }`

  const dismissedCount = Object.keys(dismissedMap).length

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-4 min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-white">
          Actionable Findings &amp; Line Evidence ({filtered.length}/{findings.length})
        </h2>
        <div className="flex items-center gap-2">
          {dismissedCount > 0 && (
            <button
              type="button"
              onClick={() => setShowDismissed(!showDismissed)}
              className="text-[11px] text-slate-400 hover:text-slate-200 cursor-pointer"
            >
              {showDismissed ? 'Hide dismissed' : `Show dismissed (${dismissedCount})`}
            </button>
          )}
          <button
            type="button"
            onClick={handleExportReport}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 cursor-pointer"
          >
            <FileText className="w-3.5 h-3.5 text-sky-400" aria-hidden="true" />
            Export Report (.md)
          </button>
        </div>
      </div>

      {run.summary && (
        <p className="text-xs text-slate-200 leading-relaxed bg-slate-950/70 border border-slate-800 rounded-lg p-3">
          {run.summary}
        </p>
      )}

      {findings.length > 0 && (
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter findings by severity or category">
          {[
            ['all', 'All'],
            ['critical', 'Critical'],
            ['high', 'High'],
            ['medium', 'Medium'],
            ['security', 'Security'],
            ['bug', 'Bugs'],
          ].map(([key, label]) => (
            <button key={key} type="button" onClick={() => setFilter(key)} className={pillClass(key)}>
              {label}
            </button>
          ))}
        </div>
      )}

      {filtered.length === 0 ? (
        <p className="text-xs text-slate-400">
          {findings.length === 0
            ? 'No separate issue cards returned for this run—check the summary, trace, or proposed write actions.'
            : 'No findings match the current filter.'}
        </p>
      ) : (
        <div className="space-y-3">
          {filtered.map((finding, idx) => {
            const dismissedReason = dismissedMap[finding.id]
            return (
              <article
                key={finding.id || idx}
                className={`rounded-lg border p-3.5 space-y-2.5 min-w-0 ${
                  dismissedReason
                    ? 'border-slate-800/60 bg-slate-950/35 opacity-70'
                    : 'border-slate-800 bg-slate-950/70'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <CategoryIcon category={finding.category} />
                    <h3 className="text-xs sm:text-sm font-semibold text-white">{finding.title}</h3>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {dismissedReason && (
                      <span className="text-[10px] uppercase px-2 py-0.5 rounded bg-slate-800 text-slate-400">
                        Dismissed: {dismissedReason}
                      </span>
                    )}
                    <span className="text-[11px] uppercase px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                      {finding.category}
                    </span>
                    <span
                      className={`text-[11px] uppercase font-semibold px-2 py-0.5 rounded border ${
                        SEVERITY_STYLES[finding.severity] || SEVERITY_STYLES.info
                      }`}
                    >
                      {finding.severity}
                    </span>
                  </div>
                </div>

                <p className="text-xs text-slate-300 leading-relaxed">{finding.description}</p>

                <div className="rounded bg-emerald-500/5 border border-emerald-500/20 p-2.5 text-xs text-emerald-200">
                  <strong className="text-emerald-300">Suggested Fix: </strong>
                  {finding.suggested_fix}
                </div>

                {finding.evidence && finding.evidence.length > 0 && (
                  <div className="space-y-1.5">
                    <p className="text-[11px] text-slate-400 font-medium">
                      Verified Evidence (click to highlight lines in Code Viewer):
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {finding.evidence.map((ev, eIdx) => (
                        <button
                          key={eIdx}
                          type="button"
                          onClick={() => onJumpToEvidence(ev)}
                          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-mono bg-amber-500/10 hover:bg-amber-500/20 text-amber-200 border border-amber-500/30 cursor-pointer"
                        >
                          <MapPin className="w-3 h-3 text-amber-400" aria-hidden="true" />
                          {ev.file}:L{ev.start_line}–L{ev.end_line}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-slate-800/80">
                  {onFixFinding && (
                    <button
                      type="button"
                      disabled={running}
                      onClick={() => onFixFinding(finding)}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-semibold bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/30 disabled:opacity-50 cursor-pointer"
                    >
                      <Wrench className="w-3 h-3" aria-hidden="true" />
                      Generate Repair for This Issue
                    </button>
                  )}

                  {!dismissedReason && (
                    <div className="flex items-center gap-1.5 text-[11px]">
                      <button
                        type="button"
                        disabled={dismissBusyId === finding.id}
                        onClick={() => handleDismiss(finding, 'false_positive')}
                        className="inline-flex items-center gap-1 px-2 py-1 rounded text-slate-400 hover:text-slate-200 hover:bg-slate-800 cursor-pointer"
                      >
                        <EyeOff className="w-3 h-3" aria-hidden="true" />
                        False Positive
                      </button>
                      <button
                        type="button"
                        disabled={dismissBusyId === finding.id}
                        onClick={() => handleDismiss(finding, 'intended')}
                        className="px-2 py-1 rounded text-slate-400 hover:text-slate-200 hover:bg-slate-800 cursor-pointer"
                      >
                        Intended
                      </button>
                    </div>
                  )}
                </div>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
