import { useEffect, useRef, useState } from 'react'
import { Play, Loader2, HelpCircle, Send, Sparkles, Square, SlidersHorizontal } from 'lucide-react'
import api from '../api/client'
import SourceSelector from '../components/SourceSelector'
import FileExplorer from '../components/FileExplorer'
import AgentTracePanel from '../components/AgentTracePanel'
import FindingsPanel from '../components/FindingsPanel'
import ApprovalQueue from '../components/ApprovalQueue'

const QUICK_GOALS = [
  {
    label: 'Repair Bugs & Create Fixed Files',
    focus: 'bug_triage',
    goal: 'Inspect all source files, cite exact bugs and vulnerabilities, and call propose_repaired_file for each buggy file with complete repaired code ready to approve and download.',
  },
  {
    label: 'Security Audit + Unit Tests',
    focus: 'security_review',
    goal: 'Audit all source files for security vulnerabilities and bugs, cite exact lines, and propose a pytest unit test file for auth_service.py.',
  },
  {
    label: 'Generate Test Suite',
    focus: 'generate_tests',
    goal: 'Inspect the repository functions and propose comprehensive unit tests with line-level evidence.',
  },
  {
    label: 'Bug Triage & Fix Patch',
    focus: 'bug_triage',
    goal: 'Identify critical bugs across Python, C++, Java, or Bash files and propose a fix patch or GitHub issue for approval.',
  },
  {
    label: 'Generate Architecture Docs',
    focus: 'documentation',
    goal: 'Read the codebase and propose clean developer documentation in README_CODEGUARD.md.',
  },
]

export default function WorkspacePage() {
  const [workspaces, setWorkspaces] = useState([])
  const [activeWorkspace, setActiveWorkspace] = useState(null)
  const [selectedFile, setSelectedFile] = useState('')
  const [highlightRange, setHighlightRange] = useState(null)

  const [goal, setGoal] = useState(QUICK_GOALS[0].goal)
  const [focus, setFocus] = useState(QUICK_GOALS[0].focus)
  const [running, setRunning] = useState(false)
  const [activeRun, setActiveRun] = useState(null)
  const [clarificationText, setClarificationText] = useState('')
  const [customRules, setCustomRules] = useState('')
  const [showRules, setShowRules] = useState(false)
  const [rulesSavedMsg, setRulesSavedMsg] = useState('')
  const [error, setError] = useState('')
  const pollTimerRef = useRef(null)

  const stopPolling = () => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current)
      pollTimerRef.current = null
    }
  }

  useEffect(() => () => stopPolling(), [])

  const watchRunUntilFinished = (runId) => {
    stopPolling()
    pollTimerRef.current = setInterval(async () => {
      try {
        const res = await api.get(`/api/agent/runs/${runId}`)
        setActiveRun(res.data)
        if (res.data.status !== 'running') {
          stopPolling()
          setRunning(false)
          if (res.data.status === 'failed' && res.data.error_message) {
            setError(res.data.error_message)
          }
        }
      } catch (err) {
        stopPolling()
        setRunning(false)
        setError(err.response?.data?.detail || err.message || 'Lost connection while tracking run.')
      }
    }, 1200)
  }

  useEffect(() => {
    api
      .get('/api/workspaces')
      .then(async (res) => {
        const list = res.data.workspaces || []
        setWorkspaces(list)
        if (list.length > 0) {
          const full = await api.get(`/api/workspaces/${list[0].id}`)
          setActiveWorkspace(full.data)
          setCustomRules(full.data.custom_rules || '')
          setSelectedFile(full.data.file_names?.[0] || '')
        }
      })
      .catch(() => {})
  }, [])

  const handleWorkspaceLoaded = (ws) => {
    setActiveWorkspace(ws)
    setCustomRules(ws.custom_rules || '')
    setSelectedFile(ws.file_names?.[0] || '')
    setHighlightRange(null)
    setWorkspaces((prev) => [ws, ...prev.filter((item) => item.id !== ws.id)])
  }

  const handleSelectWorkspace = async (wsId) => {
    if (!wsId) return
    try {
      const res = await api.get(`/api/workspaces/${wsId}`)
      setActiveWorkspace(res.data)
      setCustomRules(res.data.custom_rules || '')
      setSelectedFile(res.data.file_names?.[0] || '')
      setHighlightRange(null)
    } catch {
      setError('Could not load selected workspace.')
    }
  }

  const handleSaveRules = async () => {
    if (!activeWorkspace) return
    setRulesSavedMsg('')
    try {
      await api.patch(`/api/workspaces/${activeWorkspace.id}/rules`, { custom_rules: customRules })
      setRulesSavedMsg('Policy saved')
      setTimeout(() => setRulesSavedMsg(''), 2500)
    } catch {
      setError('Could not save team policy rules.')
    }
  }

  const launchRun = async (targetGoal, targetFocus) => {
    if (!activeWorkspace) {
      setError('Connect a code source first (e.g. click "Load Multi-Language Sample Repo").')
      return
    }
    setError('')
    setRunning(true)
    try {
      const res = await api.post('/api/agent/runs', {
        workspace_id: activeWorkspace.id,
        goal: targetGoal,
        focus: targetFocus,
      })
      setActiveRun(res.data)
      if (res.data.status === 'running') {
        watchRunUntilFinished(res.data.id)
      } else {
        setRunning(false)
      }
    } catch (err) {
      setRunning(false)
      setError(err.response?.data?.detail || err.message || 'Agent execution failed.')
    }
  }

  const handleRunAgent = async (e) => {
    e.preventDefault()
    await launchRun(goal, focus)
  }

  const handleFixFinding = async (finding) => {
    const firstFile = finding.evidence?.[0]?.file || ''
    const fileNote = firstFile ? ` in ${firstFile}` : ''
    const targetedGoal = `Fix the specific issue "${finding.title}"${fileNote} (${finding.description}). Call propose_repaired_file with the complete repaired file content so I can approve and download it.`
    setGoal(targetedGoal)
    setFocus('bug_triage')
    await launchRun(targetedGoal, 'bug_triage')
  }

  const handleCancelRun = async () => {
    if (!activeRun) return
    stopPolling()
    try {
      const res = await api.post(`/api/agent/runs/${activeRun.id}/cancel`)
      setActiveRun(res.data)
    } catch {
      // Ignore cancel errors if run already completed
    } finally {
      setRunning(false)
    }
  }

  const handleClarify = async (e) => {
    e.preventDefault()
    if (!activeRun || !clarificationText.trim()) return
    setError('')
    setRunning(true)
    try {
      const res = await api.post(`/api/agent/runs/${activeRun.id}/clarify`, {
        answer: clarificationText.trim(),
      })
      setActiveRun(res.data)
      setClarificationText('')
      if (res.data.status === 'running') {
        watchRunUntilFinished(res.data.id)
      } else {
        setRunning(false)
      }
    } catch (err) {
      setRunning(false)
      setError(err.response?.data?.detail || err.message || 'Could not submit clarification.')
    }
  }

  const refreshActiveRun = async () => {
    if (!activeRun) return
    const res = await api.get(`/api/agent/runs/${activeRun.id}`)
    setActiveRun(res.data)
  }

  const handleJumpToEvidence = (ev) => {
    if (!activeWorkspace) return
    if (activeWorkspace.files && activeWorkspace.files[ev.file] !== undefined) {
      setSelectedFile(ev.file)
      setHighlightRange(ev)
    }
  }

  return (
    <main className="max-w-[1440px] mx-auto px-4 sm:px-6 py-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-white">Engineering Agent Workbench</h1>
          <p className="text-xs sm:text-sm text-slate-400">
            Inspect repositories, verify line-level evidence, trace every tool call, and approve writes safely.
          </p>
        </div>

        {workspaces.length > 0 && (
          <div className="flex items-center gap-2">
            <label htmlFor="recent-workspace" className="text-xs text-slate-400">
              Recent source:
            </label>
            <select
              id="recent-workspace"
              value={activeWorkspace?.id || ''}
              onChange={(e) => handleSelectWorkspace(e.target.value)}
              className="rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-400"
            >
              {workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                  {ws.name} ({ws.source_type})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Code Source + Goal + File Viewer */}
        <div className="lg:col-span-5 space-y-5 min-w-0">
          <SourceSelector onWorkspaceLoaded={handleWorkspaceLoaded} />

          <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-3">
            <h2 className="text-sm font-semibold text-white">2. Assign Agent Goal</h2>

            <div className="flex flex-wrap gap-1.5">
              {QUICK_GOALS.map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => {
                    setGoal(preset.goal)
                    setFocus(preset.focus)
                  }}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 cursor-pointer"
                >
                  <Sparkles className="w-3 h-3 text-emerald-400" aria-hidden="true" />
                  {preset.label}
                </button>
              ))}
            </div>

            <form onSubmit={handleRunAgent} className="space-y-3">
              <div>
                <label htmlFor="agent-focus" className="block text-xs text-slate-300 mb-1">
                  Analysis Mode
                </label>
                <select
                  id="agent-focus"
                  value={focus}
                  onChange={(e) => setFocus(e.target.value)}
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-white focus:outline-none focus:border-emerald-400"
                >
                  <option value="auto">Auto (Plan based on goal)</option>
                  <option value="security_review">Security &amp; Code Review</option>
                  <option value="generate_tests">Unit Test Generation</option>
                  <option value="bug_triage">Bug Triage &amp; Patching</option>
                  <option value="documentation">Documentation &amp; Architecture</option>
                </select>
              </div>

              <div>
                <label htmlFor="agent-goal" className="block text-xs text-slate-300 mb-1">
                  Engineering Goal
                </label>
                <textarea
                  id="agent-goal"
                  rows={3}
                  required
                  value={goal}
                  onChange={(e) => setGoal(e.target.value)}
                  placeholder="Describe what the agent should inspect, verify, or generate..."
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-white focus:outline-none focus:border-emerald-400"
                />
              </div>

              <div className="border-t border-slate-800 pt-2">
                <button
                  type="button"
                  onClick={() => setShowRules(!showRules)}
                  className="inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-300 hover:text-emerald-300 cursor-pointer"
                >
                  <SlidersHorizontal className="w-3.5 h-3.5 text-emerald-400" aria-hidden="true" />
                  {showRules ? 'Hide Team Policy Rules' : 'Custom Team Policy Rules (optional)'}
                </button>
                {showRules && (
                  <div className="mt-2 space-y-2 rounded-lg border border-slate-800 bg-slate-950/60 p-2.5">
                    <label htmlFor="team-rules" className="block text-[11px] text-slate-400">
                      Enforce repo-specific standards (saved per workspace):
                    </label>
                    <textarea
                      id="team-rules"
                      rows={2}
                      value={customRules}
                      onChange={(e) => setCustomRules(e.target.value)}
                      placeholder="e.g., Require parameterized SQL everywhere; forbid eval(); require docstrings on public functions."
                      className="w-full rounded bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-400"
                    />
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] text-emerald-400">{rulesSavedMsg}</span>
                      <button
                        type="button"
                        disabled={!activeWorkspace}
                        onClick={handleSaveRules}
                        className="px-2.5 py-1 rounded text-[11px] font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 disabled:opacity-50 cursor-pointer"
                      >
                        Save Policy
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {error && (
                <p role="alert" className="text-xs text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-lg px-3 py-2">
                  {error}
                </p>
              )}

              <div className="flex gap-2">
                <button
                  type="submit"
                  disabled={running || !activeWorkspace}
                  className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold bg-emerald-500 hover:bg-emerald-400 text-slate-950 disabled:opacity-50 cursor-pointer"
                >
                  {running ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                      Agent Running (Live Trace)...
                    </>
                  ) : (
                    <>
                      <Play className="w-4 h-4" aria-hidden="true" />
                      Run CodeGuard Agent
                    </>
                  )}
                </button>
                {running && activeRun && (
                  <button
                    type="button"
                    onClick={handleCancelRun}
                    className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2.5 rounded-xl text-xs font-semibold bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/40 cursor-pointer"
                  >
                    <Square className="w-3.5 h-3.5" aria-hidden="true" />
                    Stop
                  </button>
                )}
              </div>
            </form>
          </section>

          <FileExplorer
            workspace={activeWorkspace}
            selectedFile={selectedFile}
            onSelectFile={(file) => {
              setSelectedFile(file)
              setHighlightRange(null)
            }}
            highlightRange={highlightRange}
          />
        </div>

        {/* Right Column: Clarification, Approval Gate, Findings & Trace */}
        <div className="lg:col-span-7 space-y-5 min-w-0">
          {activeRun?.status === 'needs_clarification' && (
            <section className="rounded-xl border border-sky-500/40 bg-sky-500/10 p-4 space-y-3">
              <div className="flex items-center gap-2 text-sky-300 font-semibold text-sm">
                <HelpCircle className="w-4 h-4" aria-hidden="true" />
                Agent Needs Clarification
              </div>
              <p className="text-xs text-slate-100">{activeRun.clarification_question}</p>
              <form onSubmit={handleClarify} className="flex gap-2">
                <label htmlFor="clarify-input" className="sr-only">
                  Clarification answer
                </label>
                <input
                  id="clarify-input"
                  type="text"
                  required
                  value={clarificationText}
                  onChange={(e) => setClarificationText(e.target.value)}
                  placeholder="Answer the agent's question to continue..."
                  className="flex-1 rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-white focus:outline-none focus:border-sky-400"
                />
                <button
                  type="submit"
                  disabled={running}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-sky-500 hover:bg-sky-400 text-slate-950 cursor-pointer"
                >
                  <Send className="w-3.5 h-3.5" aria-hidden="true" />
                  Continue
                </button>
              </form>
            </section>
          )}

          <ApprovalQueue
            runId={activeRun?.id}
            actions={activeRun?.pending_actions || []}
            onActionUpdated={refreshActiveRun}
          />
          <FindingsPanel
            run={activeRun}
            running={running}
            onJumpToEvidence={handleJumpToEvidence}
            onFixFinding={handleFixFinding}
            onFindingDismissed={refreshActiveRun}
          />
          <AgentTracePanel run={activeRun} />
        </div>
      </div>
    </main>
  )
}
