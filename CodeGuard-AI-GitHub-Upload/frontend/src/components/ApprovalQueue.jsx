import { useState } from 'react'
import { ShieldAlert, Check, X, Download, Loader2, PackageCheck, Wrench, GitCompare, Code2 } from 'lucide-react'
import api from '../api/client'
import { computeLineDiff } from '../utils/lineDiff'

export default function ApprovalQueue({ runId, actions = [], onActionUpdated }) {
  const [busyId, setBusyId] = useState('')
  const [bulkBusy, setBulkBusy] = useState(false)
  const [viewModeById, setViewModeById] = useState({})
  const [error, setError] = useState('')

  const triggerBlobDownload = (blob, filename) => {
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  }

  const downloadActionFile = async (action) => {
    const res = await api.get(`/api/actions/${action.id}/download`, { responseType: 'blob' })
    const filename = action.target_path.split('/').pop() || 'repaired-file.txt'
    triggerBlobDownload(res.data, filename)
  }

  const downloadBundleZip = async () => {
    if (!runId) return
    setError('')
    try {
      const res = await api.get(`/api/agent/runs/${runId}/download-bundle`, { responseType: 'blob' })
      triggerBlobDownload(res.data, `codeguard-repaired-${runId.slice(0, 8)}.zip`)
    } catch {
      setError('Could not download repaired files bundle.')
    }
  }

  const handleDecision = async (action, decision) => {
    setError('')
    setBusyId(action.id)
    try {
      await api.post(`/api/actions/${action.id}/decide`, {
        decision,
        comment:
          decision === 'approve'
            ? 'Reviewed and approved by engineer'
            : 'Rejected during review',
      })
      if (decision === 'approve' && action.action_type !== 'create_github_issue') {
        await downloadActionFile(action)
      }
      await onActionUpdated()
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to record approval decision.')
    } finally {
      setBusyId('')
    }
  }

  const pendingFileActions = actions.filter(
    (a) => a.status === 'pending' && a.action_type !== 'create_github_issue'
  )
  const approvedFileActions = actions.filter(
    (a) => a.status === 'approved' && a.action_type !== 'create_github_issue'
  )

  const handleApproveAllAndDownload = async () => {
    if (!pendingFileActions.length) return
    setError('')
    setBulkBusy(true)
    try {
      for (const action of pendingFileActions) {
        await api.post(`/api/actions/${action.id}/decide`, {
          decision: 'approve',
          comment: 'Batch approved for repaired file download',
        })
      }
      await onActionUpdated()
      await downloadBundleZip()
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed while approving repaired files.')
    } finally {
      setBulkBusy(false)
    }
  }

  return (
    <section className="rounded-xl border border-amber-500/30 bg-slate-900/90 p-4 space-y-3 min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-400" aria-hidden="true" />
          Write-Action &amp; Repaired File Approval Gate
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          {pendingFileActions.length > 1 && (
            <button
              type="button"
              disabled={bulkBusy}
              onClick={handleApproveAllAndDownload}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-emerald-500 hover:bg-emerald-400 text-slate-950 disabled:opacity-60 cursor-pointer"
            >
              {bulkBusy ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <PackageCheck className="w-3.5 h-3.5" aria-hidden="true" />
              )}
              Approve All &amp; Download (.zip)
            </button>
          )}
          {approvedFileActions.length > 0 && runId && (
            <button
              type="button"
              onClick={downloadBundleZip}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 border border-sky-500/40 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              Download Bundle ({approvedFileActions.length})
            </button>
          )}
          {pendingFileActions.length === 0 && approvedFileActions.length === 0 && (
            <span className="text-[11px] text-amber-300">
              No file or GitHub write runs without approval
            </span>
          )}
        </div>
      </div>

      {error && (
        <p role="alert" className="text-xs text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-lg px-3 py-2">
          {error}
        </p>
      )}

      {actions.length === 0 ? (
        <p className="text-xs text-slate-400">
          No write actions proposed yet. Ask the agent to repair buggy files, generate unit tests, or write docs to preview diffs and download them here.
        </p>
      ) : (
        <div className="space-y-3">
          {actions.map((action) => {
            const isRepaired = action.action_type === 'repair_source_file'
            const hasDiff = typeof action.original_content === 'string'
            const mode = viewModeById[action.id] || (hasDiff ? 'diff' : 'code')
            const diffLines = hasDiff && mode === 'diff'
              ? computeLineDiff(action.original_content, action.content)
              : []
            const addedCount = diffLines.filter((d) => d.type === 'added').length
            const removedCount = diffLines.filter((d) => d.type === 'removed').length

            return (
              <article
                key={action.id}
                className="rounded-lg border border-slate-800 bg-slate-950/80 p-3.5 space-y-2.5 min-w-0"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="min-w-0">
                    <h3 className="text-xs sm:text-sm font-semibold text-white flex items-center gap-1.5">
                      {isRepaired && <Wrench className="w-3.5 h-3.5 text-emerald-400 shrink-0" aria-hidden="true" />}
                      <span className="truncate">{action.title}</span>
                    </h3>
                    <p className="text-[11px] text-slate-400 font-mono">
                      {action.action_type} → {action.target_path}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    {hasDiff && (
                      <div className="inline-flex rounded-lg border border-slate-700 overflow-hidden text-[11px]">
                        <button
                          type="button"
                          onClick={() => setViewModeById((prev) => ({ ...prev, [action.id]: 'diff' }))}
                          className={`inline-flex items-center gap-1 px-2 py-1 cursor-pointer ${
                            mode === 'diff'
                              ? 'bg-sky-500/20 text-sky-300 font-semibold'
                              : 'bg-slate-900 text-slate-400 hover:text-white'
                          }`}
                        >
                          <GitCompare className="w-3 h-3" aria-hidden="true" />
                          Diff
                        </button>
                        <button
                          type="button"
                          onClick={() => setViewModeById((prev) => ({ ...prev, [action.id]: 'code' }))}
                          className={`inline-flex items-center gap-1 px-2 py-1 cursor-pointer ${
                            mode === 'code'
                              ? 'bg-emerald-500/20 text-emerald-300 font-semibold'
                              : 'bg-slate-900 text-slate-400 hover:text-white'
                          }`}
                        >
                          <Code2 className="w-3 h-3" aria-hidden="true" />
                          Full File
                        </button>
                      </div>
                    )}
                    <span
                      className={`text-[11px] font-semibold uppercase px-2 py-0.5 rounded-full border ${
                        action.status === 'approved'
                          ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                          : action.status === 'rejected'
                          ? 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                          : 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                      }`}
                    >
                      {action.status}
                    </span>
                  </div>
                </div>

                <p className="text-xs text-slate-300">{action.rationale}</p>

                {hasDiff && mode === 'diff' ? (
                  <div className="rounded-lg border border-slate-800 bg-slate-950 overflow-hidden">
                    <div className="px-3 py-1.5 border-b border-slate-800 bg-slate-900/80 flex items-center justify-between text-[11px] font-mono">
                      <span className="text-slate-400">Original vs. Repaired ({action.target_path})</span>
                      <span className="flex items-center gap-2">
                        <span className="text-emerald-400">+{addedCount}</span>
                        <span className="text-rose-400">-{removedCount}</span>
                      </span>
                    </div>
                    <div className="overflow-auto max-h-64 text-[11px] font-mono leading-5">
                      <table className="w-full border-collapse">
                        <tbody>
                          {diffLines.map((row, idx) => (
                            <tr
                              key={idx}
                              className={
                                row.type === 'added'
                                  ? 'bg-emerald-500/15 text-emerald-200'
                                  : row.type === 'removed'
                                  ? 'bg-rose-500/15 text-rose-200'
                                  : 'text-slate-400'
                              }
                            >
                              <td className="select-none px-2 text-right text-slate-500 w-8 border-r border-slate-800/70">
                                {row.oldLine ?? ''}
                              </td>
                              <td className="select-none px-2 text-right text-slate-500 w-8 border-r border-slate-800/70">
                                {row.newLine ?? ''}
                              </td>
                              <td className="select-none px-1.5 w-4 font-bold">
                                {row.type === 'added' ? '+' : row.type === 'removed' ? '-' : ' '}
                              </td>
                              <td className="whitespace-pre pr-3">{row.text || ' '}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ) : (
                  <pre className="text-[11px] text-slate-200 bg-slate-900 border border-slate-800 rounded-lg p-2.5 overflow-auto max-h-48 whitespace-pre-wrap">
                    {action.content}
                  </pre>
                )}

                {action.status === 'pending' && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    <button
                      type="button"
                      disabled={busyId === action.id || bulkBusy}
                      onClick={() => handleDecision(action, 'approve')}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-500 hover:bg-emerald-400 text-slate-950 disabled:opacity-60 cursor-pointer"
                    >
                      {busyId === action.id ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <Check className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      {action.action_type === 'create_github_issue'
                        ? 'Approve & Create Issue'
                        : isRepaired
                        ? 'Approve & Auto-Download Repaired File'
                        : 'Approve & Auto-Download File'}
                    </button>
                    <button
                      type="button"
                      disabled={busyId === action.id || bulkBusy}
                      onClick={() => handleDecision(action, 'reject')}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/40 disabled:opacity-60 cursor-pointer"
                    >
                      <X className="w-3.5 h-3.5" aria-hidden="true" />
                      Reject
                    </button>
                  </div>
                )}

                {action.execution_result && (
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-300 bg-slate-900/70 border border-slate-800 rounded px-3 py-2">
                    <span>{action.execution_result}</span>
                    {action.status === 'approved' && action.action_type !== 'create_github_issue' && (
                      <button
                        type="button"
                        onClick={() => downloadActionFile(action)}
                        className="inline-flex items-center gap-1 text-emerald-300 hover:text-emerald-200 font-medium cursor-pointer"
                      >
                        <Download className="w-3.5 h-3.5" aria-hidden="true" />
                        Download Again
                      </button>
                    )}
                  </div>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
