import { ListChecks, Wrench, CheckCircle2, XCircle, Clock, ShieldAlert } from 'lucide-react'

export default function AgentTracePanel({ run }) {
  if (!run) {
    return (
      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 text-xs text-slate-400">
        Enter an engineering goal and launch the agent to inspect its live plan, tool calls, inputs, and observations.
      </section>
    )
  }

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-4 min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <ListChecks className="w-4 h-4 text-emerald-400" aria-hidden="true" />
          Agent Plan &amp; Step-by-Step Execution Trace
        </h2>
        <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
          Status: {run.status}
        </span>
      </div>

      {run.plan && run.plan.length > 0 && (
        <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-1.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400">
            Execution Plan
          </p>
          <ol className="list-decimal list-inside space-y-1 text-xs text-slate-200">
            {run.plan.map((step, i) => (
              <li key={i}>{step}</li>
            ))}
          </ol>
        </div>
      )}

      <div className="space-y-2.5">
        {(run.trace || []).map((item, idx) => (
          <article
            key={idx}
            className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 space-y-2 text-xs min-w-0"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 font-medium text-white">
                <span className="text-[11px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                  #{item.step_index || idx + 1}
                </span>
                {item.kind === 'tool_call' ? (
                  <>
                    <Wrench className="w-3.5 h-3.5 text-sky-400" aria-hidden="true" />
                    <code className="text-sky-300">{item.tool_name}</code>
                  </>
                ) : (
                  <span>{item.title || item.kind}</span>
                )}
              </div>

              <div className="flex items-center gap-2 text-[11px]">
                {item.requires_approval && (
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    <ShieldAlert className="w-3 h-3" aria-hidden="true" />
                    Approval Required
                  </span>
                )}
                {typeof item.duration_ms === 'number' && (
                  <span className="inline-flex items-center gap-1 text-slate-400">
                    <Clock className="w-3 h-3" aria-hidden="true" />
                    {item.duration_ms}ms
                  </span>
                )}
                {item.kind === 'tool_call' &&
                  (item.ok ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" aria-label="Tool succeeded" />
                  ) : (
                    <XCircle className="w-3.5 h-3.5 text-rose-400" aria-label="Tool error handled" />
                  ))}
              </div>
            </div>

            {item.inputs && Object.keys(item.inputs).length > 0 && (
              <div className="text-[11px] text-slate-400 overflow-auto">
                <span className="text-slate-500">Inputs: </span>
                <code className="text-slate-300">{JSON.stringify(item.inputs)}</code>
              </div>
            )}

            {item.observation && (
              <pre className="text-[11px] text-slate-300 bg-slate-900/90 border border-slate-800 rounded p-2 overflow-auto max-h-36 whitespace-pre-wrap break-words">
                {item.observation}
              </pre>
            )}
          </article>
        ))}
      </div>
    </section>
  )
}
