import { FileCode2 } from 'lucide-react'

export default function FileExplorer({
  workspace,
  selectedFile,
  onSelectFile,
  highlightRange,
}) {
  if (!workspace) {
    return (
      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-xs text-slate-400">
        Connect a GitHub repository, upload source files, or load the sample repo to inspect source lines.
      </section>
    )
  }

  const fileNames = workspace.file_names || Object.keys(workspace.files || {})
  const activeContent = selectedFile ? workspace.files?.[selectedFile] ?? '' : ''
  const lines = activeContent ? activeContent.split('\n') : []

  const isHighlighted = (lineNumber) => {
    if (!highlightRange || highlightRange.file !== selectedFile) return false
    return lineNumber >= highlightRange.start_line && lineNumber <= highlightRange.end_line
  }

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/80 overflow-hidden flex flex-col min-w-0">
      <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between gap-2 bg-slate-900">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-white truncate">{workspace.name}</h2>
          <p className="text-[11px] text-slate-400">
            Source: {workspace.source_type} • {fileNames.length} files indexed
          </p>
        </div>
        {highlightRange && highlightRange.file === selectedFile && (
          <span className="text-[11px] px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30 shrink-0">
            Evidence L{highlightRange.start_line}–L{highlightRange.end_line}
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-[200px_1fr] min-h-[300px] max-h-[440px]">
        <div className="border-b md:border-b-0 md:border-r border-slate-800 overflow-auto p-2 space-y-1 bg-slate-950/40">
          {fileNames.map((file) => (
            <button
              key={file}
              type="button"
              onClick={() => onSelectFile(file)}
              className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs flex items-center gap-2 cursor-pointer transition-colors ${
                selectedFile === file
                  ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                  : 'text-slate-300 hover:bg-slate-800/80'
              }`}
            >
              <FileCode2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
              <span className="truncate">{file}</span>
            </button>
          ))}
        </div>

        <div className="overflow-auto bg-slate-950 p-3 text-xs leading-5 font-mono min-w-0">
          {selectedFile ? (
            <table className="w-full border-collapse">
              <tbody>
                {lines.map((line, index) => {
                  const lineNo = index + 1
                  const highlighted = isHighlighted(lineNo)
                  return (
                    <tr
                      key={lineNo}
                      className={highlighted ? 'bg-amber-500/20' : 'hover:bg-slate-900/60'}
                    >
                      <td className="select-none pr-3 text-right text-slate-500 w-10 align-top">
                        {lineNo}
                      </td>
                      <td className="whitespace-pre text-slate-200">{line || ' '}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          ) : (
            <p className="text-slate-500">Select a file on the left to inspect its numbered lines.</p>
          )}
        </div>
      </div>
    </section>
  )
}
