# CodeGuard AI — Coding & DevOps Agent (Theme 5)

CodeGuard AI is a full-stack AI engineering agent that connects to real repositories (via GitHub REST API, file upload, or the built-in multi-language sample repo), plans multi-step code inspections, executes deterministic static analysis + line-level code reading tools, cites exact files and line numbers as evidence, and **requires explicit human approval before any write action** runs.

---

## Problem Statement

Engineering teams spend hours every week triaging security flaws, reading unfamiliar multi-language codebases (Python, C++, Java, Bash), writing missing unit tests, and drafting documentation. Generic chat assistants guess line numbers, hallucinate fixes, or risk unsafe autonomous edits.

## Solution Description

CodeGuard AI solves this with a **Plan → Inspect → Cite Evidence → Propose Write (Approve/Reject)** workflow:
- **Agents Built:** A Gemini Flash (`gemini-3.5-flash-lite` with automatic model fallback via `google-genai` Interactions API) Coding & DevOps Agent with bounded turn limits, background streaming/polling, ambiguity clarification, and Pydantic-validated structured outputs.
- **Real Tools Used:**
  1. `list_repo_files` — Indexes repository files, line counts, and byte sizes.
  2. `read_file_lines` — Reads exact numbered source lines (`L1–L120`) so every finding is backed by real file/line evidence.
  3. `search_code` — Searches symbols, imports, and patterns across all indexed files.
  4. `run_static_scan` — Runs deterministic Python AST + regex security/bug rules across Python, C++, Java, Bash, and JS/TS.
  5. `propose_write_action` — Queues generated unit tests, documentation, fix patches, or GitHub issues into a pending approval queue.
  6. `propose_repaired_file` — Proposes complete repaired source files with an interactive **Original vs. Repaired Diff** viewer and auto-download (single file or `.zip` bundle) upon approval. **Never executes writes automatically.**
- **Developer Triage & Policy Features:**
  - **Custom Team Policy Rules** saved per workspace, **Severity/Category Filters**, **False-Positive/Intended Dismissals**, **One-Click "Generate Repair for This Issue"**, and **Markdown Report Export (`.md`)**.
- **Security & Credential Hygiene:**
  - `GEMINI_API_KEY`, `JWT_SECRET`, and optional `GITHUB_TOKEN` live **only** in `backend/.env` and are never sent to the frontend.
  - User authentication uses **bcrypt** password hashing and **JWT** bearer tokens.
  - Repository files are treated strictly as **untrusted data** (prompt-injection guardrail), and path-traversal checks sanitize all file paths.

---

## Architecture

```mermaid
flowchart LR
    U[Engineer in React + Vite UI] -->|JWT Auth + Goal| API[FastAPI Backend]
    API --> SRC[Code Sources: GitHub API / File Upload / Sample Repo]
    API --> AG[Gemini Flash Agent Loop + Fallback]
    AG -->|Function Calling + Pydantic Validation| TOOLS[list_repo_files / read_file_lines / search_code / run_static_scan]
    TOOLS --> AG
    AG -->|propose_write_action / propose_repaired_file| GATE[(Pending Approval Queue + Diff View)]
    GATE -->|User Clicks Approve| EXEC[Auto-Download Repaired File / Zip / GitHub Issue]
    GATE -->|User Clicks Reject| AUDIT[(Audit Log in SQLite)]
```

---

## Local Setup & Execution Steps

### Prerequisites
- Python 3.11+ (`python --version`)
- Node.js 18+ (`node -v`)
- A free Google Gemini API key from [Google AI Studio](https://aistudio.google.com/)

### 1. Backend Setup (`FastAPI` + `SQLite` + `Gemini`)
```bash
cd backend
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env
```
Open `backend/.env` and set your real `GEMINI_API_KEY`:
```env
GEMINI_API_KEY=your_real_gemini_api_key
JWT_SECRET=any-long-random-secret-string
```
Start the backend API on `http://127.0.0.1:8000`:
```bash
uvicorn app.main:app --reload --reload-dir app --port 8000
```

Run backend unit tests:
```bash
pytest -v
```

### 2. Frontend Setup (`React` + `Vite` + `Tailwind CSS`)
Open a second terminal:
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** in your browser and click **One-Click Demo Engineer Login** (or register a new account).

---

## Deployment Guide (Free Tier)

1. **Backend (Render / Railway / Fly.io):**
   - Root directory: `backend`
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Environment variables: `GEMINI_API_KEY`, `JWT_SECRET`, `CORS_ORIGINS=https://your-vercel-app.vercel.app`, and optional `GITHUB_TOKEN`.
2. **Frontend (Vercel / Netlify):**
   - Root directory: `frontend`
   - Build command: `npm run build`
   - Output directory: `dist`
   - Environment variable: `VITE_API_BASE_URL=https://your-render-backend.onrender.com`
