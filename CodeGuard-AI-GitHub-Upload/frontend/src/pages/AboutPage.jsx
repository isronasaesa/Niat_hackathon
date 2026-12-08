import { ShieldCheck, Cpu, Wrench, Lock } from 'lucide-react'

export default function AboutPage() {
  return (
    <main className="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="space-y-2">
        <h1 className="text-2xl font-bold text-white">CodeGuard AI — Theme 5 Architecture</h1>
        <p className="text-sm text-slate-400">
          Built for the Coding &amp; DevOps Agents track: real repository inspection, deterministic static scanning,
          line-numbered evidence, and strict human approval gates.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <article className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-2">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="w-4 h-4 text-emerald-400" aria-hidden="true" />
            Gemini Agent Loop &amp; Fallback
          </h2>
          <p className="text-xs text-slate-300 leading-relaxed">
            Uses Google Gemini Interactions API function calling with a bounded turn limit, automatic API retries,
            and structured JSON output validated by Pydantic schemas.
          </p>
        </article>

        <article className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-2">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Wrench className="w-4 h-4 text-sky-400" aria-hidden="true" />
            5 Real Backend Tools
          </h2>
          <ul className="text-xs text-slate-300 space-y-1 list-disc list-inside">
            <li><code>list_repo_files</code> — Enumerates repo files &amp; line counts</li>
            <li><code>read_file_lines</code> — Reads exact numbered lines for evidence</li>
            <li><code>search_code</code> — Cross-file symbol/pattern search</li>
            <li><code>run_static_scan</code> — Python AST + C++/Java/Bash security rules</li>
            <li><code>propose_write_action</code> — Queues tests/docs/patches for approval</li>
          </ul>
        </article>

        <article className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-2">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-amber-400" aria-hidden="true" />
            Human-in-the-Loop Write Gate
          </h2>
          <p className="text-xs text-slate-300 leading-relaxed">
            The agent can never modify files or open GitHub issues autonomously. Every write proposal pauses in a
            pending queue until an authenticated user clicks Approve or Reject.
          </p>
        </article>

        <article className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 space-y-2">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Lock className="w-4 h-4 text-rose-400" aria-hidden="true" />
            Credential &amp; Injection Safety
          </h2>
          <p className="text-xs text-slate-300 leading-relaxed">
            <code>GEMINI_API_KEY</code>, <code>JWT_SECRET</code>, and optional <code>GITHUB_TOKEN</code> never leave
            the FastAPI backend. Repository source code is explicitly marked as untrusted data.
          </p>
        </article>
      </div>
    </main>
  )
}
