import { useState } from 'react'
import { Github, Upload, FolderCode, Loader2, Lock } from 'lucide-react'
import api from '../api/client'

export default function SourceSelector({ onWorkspaceLoaded }) {
  const [mode, setMode] = useState('sample')
  const [repoUrl, setRepoUrl] = useState('pallets/flask')
  const [branch, setBranch] = useState('')
  const [workspaceName, setWorkspaceName] = useState('Uploaded Project')
  const [selectedFiles, setSelectedFiles] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleLoadSample = async () => {
    setError('')
    setLoading(true)
    try {
      const res = await api.post('/api/workspaces/sample')
      onWorkspaceLoaded(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load sample repository.')
    } finally {
      setLoading(false)
    }
  }

  const handleLoadGithub = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await api.post('/api/workspaces/github', {
        repo_url: repoUrl,
        branch: branch.trim() || null,
      })
      onWorkspaceLoaded(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not fetch GitHub repository.')
    } finally {
      setLoading(false)
    }
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!selectedFiles.length) {
      setError('Select one or more source code files first.')
      return
    }
    setError('')
    setLoading(true)
    try {
      const formData = new FormData()
      formData.append('workspace_name', workspaceName || 'Uploaded Source Files')
      for (const file of selectedFiles) {
        formData.append('files', file, file.webkitRelativePath || file.name)
      }
      const res = await api.post('/api/workspaces/upload', formData)
      onWorkspaceLoaded(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'File upload failed.')
    } finally {
      setLoading(false)
    }
  }

  const tabClass = (key) =>
    `flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium cursor-pointer transition-colors ${
      mode === key
        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
        : 'bg-slate-800/70 text-slate-300 border border-slate-700/70 hover:bg-slate-800'
    }`

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-white">1. Connect Code Source</h2>
        <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
          <Lock className="w-3 h-3 text-emerald-400" aria-hidden="true" />
          Tokens stay on backend
        </span>
      </div>

      <div className="flex gap-2" role="tablist" aria-label="Code source options">
        <button type="button" role="tab" aria-selected={mode === 'sample'} onClick={() => setMode('sample')} className={tabClass('sample')}>
          <FolderCode className="w-3.5 h-3.5" aria-hidden="true" />
          Sample Repo
        </button>
        <button type="button" role="tab" aria-selected={mode === 'github'} onClick={() => setMode('github')} className={tabClass('github')}>
          <Github className="w-3.5 h-3.5" aria-hidden="true" />
          GitHub URL
        </button>
        <button type="button" role="tab" aria-selected={mode === 'upload'} onClick={() => setMode('upload')} className={tabClass('upload')}>
          <Upload className="w-3.5 h-3.5" aria-hidden="true" />
          Upload Files
        </button>
      </div>

      {mode === 'sample' && (
        <div className="space-y-2.5 text-xs text-slate-300">
          <p className="text-slate-400 leading-relaxed">
            Loads a built-in multi-language demo repo (<code className="text-emerald-300">auth_service.py</code>,{' '}
            <code className="text-emerald-300">memory_cache.cpp</code>,{' '}
            <code className="text-emerald-300">OrderProcessor.java</code>,{' '}
            <code className="text-emerald-300">deploy.sh</code>) containing realistic bugs &amp; security risks.
          </p>
          <button
            type="button"
            disabled={loading}
            onClick={handleLoadSample}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-emerald-500 hover:bg-emerald-400 text-slate-950 disabled:opacity-60 cursor-pointer"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : <FolderCode className="w-4 h-4" aria-hidden="true" />}
            Load Multi-Language Sample Repo
          </button>
        </div>
      )}

      {mode === 'github' && (
        <form onSubmit={handleLoadGithub} className="space-y-2.5">
          <div>
            <label htmlFor="github-url" className="block text-xs text-slate-300 mb-1">
              GitHub Repo URL or owner/repo
            </label>
            <input
              id="github-url"
              type="text"
              required
              value={repoUrl}
              onChange={(e) => setRepoUrl(e.target.value)}
              placeholder="https://github.com/owner/repo"
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-white focus:outline-none focus:border-emerald-400"
            />
          </div>
          <div>
            <label htmlFor="github-branch" className="block text-xs text-slate-300 mb-1">
              Branch (optional, defaults to repo default branch)
            </label>
            <input
              id="github-branch"
              type="text"
              value={branch}
              onChange={(e) => setBranch(e.target.value)}
              placeholder="main"
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-white focus:outline-none focus:border-emerald-400"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-emerald-500 hover:bg-emerald-400 text-slate-950 disabled:opacity-60 cursor-pointer"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : <Github className="w-4 h-4" aria-hidden="true" />}
            Fetch Repository via GitHub API
          </button>
        </form>
      )}

      {mode === 'upload' && (
        <form onSubmit={handleUpload} className="space-y-2.5">
          <div>
            <label htmlFor="upload-ws-name" className="block text-xs text-slate-300 mb-1">
              Workspace Name
            </label>
            <input
              id="upload-ws-name"
              type="text"
              value={workspaceName}
              onChange={(e) => setWorkspaceName(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-white focus:outline-none focus:border-emerald-400"
            />
          </div>
          <div>
            <label htmlFor="upload-files" className="block text-xs text-slate-300 mb-1">
              Select Code Files (.py, .cpp, .java, .sh, .js, etc.)
            </label>
            <input
              id="upload-files"
              type="file"
              multiple
              onChange={(e) => setSelectedFiles(Array.from(e.target.files || []))}
              className="w-full text-xs text-slate-300 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-slate-800 file:text-emerald-300 hover:file:bg-slate-700"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-emerald-500 hover:bg-emerald-400 text-slate-950 disabled:opacity-60 cursor-pointer"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : <Upload className="w-4 h-4" aria-hidden="true" />}
            Upload &amp; Index Files ({selectedFiles.length})
          </button>
        </form>
      )}

      {error && (
        <p role="alert" className="text-xs text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-lg px-3 py-2">
          {error}
        </p>
      )}
    </section>
  )
}
