"""FastAPI entrypoint for CodeGuard AI."""

from __future__ import annotations

import io
import json
import threading
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse

from .agent import run_agent_loop
from .auth import authenticate_user, create_access_token, get_current_user, register_user
from .config import settings
from .db import db_session, init_db, log_audit, utc_now
from .repo_loader import (
    fetch_github_repo_files,
    load_sample_repo_files,
    load_uploaded_files,
    parse_github_owner_repo,
    sanitize_rel_path,
)
from .schemas import (
    AgentRunRequest,
    ApprovalDecisionRequest,
    AuthResponse,
    ClarificationReplyRequest,
    FindingDismissRequest,
    GitHubConnectRequest,
    LoginRequest,
    RegisterRequest,
    WorkspaceRulesRequest,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="CodeGuard AI API",
    description="Theme 5 Coding & DevOps Agent with visible tool traces, line-number evidence, and approval gates.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "model": settings.GEMINI_MODEL,
        "gemini_configured": bool(
            settings.GEMINI_API_KEY and settings.GEMINI_API_KEY != "your_gemini_api_key_here"
        ),
        "github_token_configured": bool(settings.GITHUB_TOKEN),
    }


# --- Authentication ---

@app.post("/api/auth/register", response_model=AuthResponse)
def register(body: RegisterRequest) -> AuthResponse:
    token, user = register_user(body.name, body.email, body.password)
    return AuthResponse(token=token, user=user)


@app.post("/api/auth/login", response_model=AuthResponse)
def login(body: LoginRequest) -> AuthResponse:
    token, user = authenticate_user(body.email, body.password)
    return AuthResponse(token=token, user=user)


@app.post("/api/auth/demo", response_model=AuthResponse)
def demo_login() -> AuthResponse:
    """One-click demo sign-in for hackathon evaluation."""
    token, user = authenticate_user("demo@codeguard.dev", "DemoGuard123!")
    return AuthResponse(token=token, user=user)


@app.get("/api/auth/me")
def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"user": user}


# --- Code Source Workspaces ---

def _save_workspace(
    user_id: str,
    name: str,
    source_type: str,
    files: dict[str, str],
    repo_url: str | None = None,
    branch: str | None = None,
) -> dict[str, Any]:
    ws_id = str(uuid.uuid4())
    created_at = utc_now()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO workspaces (id, user_id, name, source_type, repo_url, branch, files_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (ws_id, user_id, name, source_type, repo_url, branch, json.dumps(files), created_at),
        )
        log_audit(
            conn,
            user_id,
            "workspace_created",
            {"workspace_id": ws_id, "source_type": source_type, "file_count": len(files), "name": name},
        )
    return {
        "id": ws_id,
        "name": name,
        "source_type": source_type,
        "repo_url": repo_url,
        "branch": branch,
        "custom_rules": "",
        "file_names": sorted(files.keys()),
        "files": files,
        "created_at": created_at,
    }


@app.post("/api/workspaces/sample")
def create_sample_workspace(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    files = load_sample_repo_files()
    return _save_workspace(
        user_id=user["id"],
        name="sample-demo-repo (Python, C++, Java, Bash)",
        source_type="sample",
        files=files,
    )


@app.post("/api/workspaces/github")
async def create_github_workspace(
    body: GitHubConnectRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    repo_data = await fetch_github_repo_files(body.repo_url, body.branch)
    return _save_workspace(
        user_id=user["id"],
        name=repo_data["repo_slug"],
        source_type="github",
        files=repo_data["files"],
        repo_url=repo_data["repo_url"],
        branch=repo_data["branch"],
    )


@app.post("/api/workspaces/upload")
async def create_upload_workspace(
    workspace_name: str = Form(default="Uploaded Source Files"),
    files: list[UploadFile] = File(...),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    loaded = await load_uploaded_files(files)
    clean_name = workspace_name.strip()[:100] or "Uploaded Source Files"
    return _save_workspace(
        user_id=user["id"],
        name=clean_name,
        source_type="upload",
        files=loaded,
    )


@app.get("/api/workspaces")
def list_workspaces(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, name, source_type, repo_url, branch, files_json, created_at
            FROM workspaces WHERE user_id = ? ORDER BY created_at DESC LIMIT 20
            """,
            (user["id"],),
        ).fetchall()
    items = []
    for row in rows:
        file_map = json.loads(row["files_json"])
        items.append(
            {
                "id": row["id"],
                "name": row["name"],
                "source_type": row["source_type"],
                "repo_url": row["repo_url"],
                "branch": row["branch"],
                "file_names": sorted(file_map.keys()),
                "created_at": row["created_at"],
            }
        )
    return {"workspaces": items}


@app.get("/api/workspaces/{workspace_id}")
def get_workspace(workspace_id: str, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM workspaces WHERE id = ? AND user_id = ?",
            (workspace_id, user["id"]),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    files = json.loads(row["files_json"])
    return {
        "id": row["id"],
        "name": row["name"],
        "source_type": row["source_type"],
        "repo_url": row["repo_url"],
        "branch": row["branch"],
        "custom_rules": row["custom_rules"] or "",
        "file_names": sorted(files.keys()),
        "files": files,
        "created_at": row["created_at"],
    }


@app.patch("/api/workspaces/{workspace_id}/rules")
def update_workspace_rules(
    workspace_id: str,
    body: WorkspaceRulesRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute(
            "SELECT id FROM workspaces WHERE id = ? AND user_id = ?",
            (workspace_id, user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Workspace not found.")
        cleaned = body.custom_rules.strip()
        conn.execute("UPDATE workspaces SET custom_rules = ? WHERE id = ?", (cleaned, workspace_id))
        log_audit(conn, user["id"], "workspace_rules_updated", {"workspace_id": workspace_id, "length": len(cleaned)})
    return {"workspace_id": workspace_id, "custom_rules": cleaned}


# --- Agent Runs ---

def _hydrate_run(conn: Any, row: Any) -> dict[str, Any]:
    actions = conn.execute(
        "SELECT * FROM pending_actions WHERE run_id = ? ORDER BY created_at ASC",
        (row["id"],),
    ).fetchall()
    ws_row = conn.execute("SELECT files_json FROM workspaces WHERE id = ?", (row["workspace_id"],)).fetchone()
    ws_files = json.loads(ws_row["files_json"]) if ws_row else {}
    feedback_rows = conn.execute(
        "SELECT finding_id, reason FROM finding_feedback WHERE run_id = ?",
        (row["id"],),
    ).fetchall()
    dismissed_map = {f["finding_id"]: f["reason"] for f in feedback_rows}

    return {
        "id": row["id"],
        "workspace_id": row["workspace_id"],
        "goal": row["goal"],
        "focus": row["focus"],
        "status": row["status"],
        "plan": json.loads(row["plan_json"]),
        "trace": json.loads(row["trace_json"]),
        "findings": json.loads(row["findings_json"]),
        "dismissed_findings": dismissed_map,
        "summary": row["summary"],
        "clarification_question": row["clarification_question"],
        "error_message": row["error_message"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "pending_actions": [
            {
                "id": a["id"],
                "run_id": a["run_id"],
                "action_type": a["action_type"],
                "target_path": a["target_path"],
                "title": a["title"],
                "rationale": a["rationale"],
                "content": a["content"],
                "original_content": ws_files.get(a["target_path"]),
                "evidence_files": json.loads(a["evidence_json"]),
                "status": a["status"],
                "decision_comment": a["decision_comment"],
                "execution_result": a["execution_result"],
                "created_at": a["created_at"],
                "decided_at": a["decided_at"],
            }
            for a in actions
        ],
    }


def _run_agent_background(
    run_id: str,
    user_id: str,
    workspace_id: str,
    goal: str,
    focus: str,
    files: dict[str, str],
    existing_history: list[dict[str, Any]] | None = None,
    existing_trace: list[dict[str, Any]] | None = None,
    clarification_answer: str | None = None,
    custom_rules: str = "",
    dismissed_notes: list[str] | None = None,
) -> None:
    try:
        run_agent_loop(
            run_id=run_id,
            user_id=user_id,
            workspace_id=workspace_id,
            goal=goal,
            focus=focus,
            files=files,
            existing_history=existing_history,
            existing_trace=existing_trace,
            clarification_answer=clarification_answer,
            custom_rules=custom_rules,
            dismissed_notes=dismissed_notes,
        )
    except Exception as exc:
        with db_session() as conn:
            conn.execute(
                "UPDATE agent_runs SET status = 'failed', error_message = ?, updated_at = ? WHERE id = ?",
                (str(exc), utc_now(), run_id),
            )
            log_audit(conn, user_id, "agent_run_failed", {"error": str(exc)}, run_id=run_id)


@app.post("/api/agent/runs")
def start_agent_run(
    body: AgentRunRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with db_session() as conn:
        ws = conn.execute(
            "SELECT * FROM workspaces WHERE id = ? AND user_id = ?",
            (body.workspace_id, user["id"]),
        ).fetchone()
        if not ws:
            raise HTTPException(status_code=404, detail="Workspace not found.")
        files = json.loads(ws["files_json"])
        custom_rules = ws["custom_rules"] or ""
        dismissed_rows = conn.execute(
            """
            SELECT finding_title, reason
            FROM finding_feedback
            WHERE workspace_id = ? AND user_id = ?
            ORDER BY created_at DESC LIMIT 10
            """,
            (body.workspace_id, user["id"]),
        ).fetchall()
        dismissed_notes = [f"{r['finding_title']} ({r['reason']})" for r in dismissed_rows if r["finding_title"]]

        run_id = str(uuid.uuid4())
        now = utc_now()
        conn.execute(
            """
            INSERT INTO agent_runs (id, user_id, workspace_id, goal, focus, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'running', ?, ?)
            """,
            (run_id, user["id"], body.workspace_id, body.goal.strip(), body.focus, now, now),
        )
        log_audit(
            conn,
            user["id"],
            "agent_run_started",
            {"workspace_id": body.workspace_id, "goal": body.goal, "focus": body.focus},
            run_id=run_id,
        )
        row = conn.execute("SELECT * FROM agent_runs WHERE id = ?", (run_id,)).fetchone()
        initial_payload = _hydrate_run(conn, row)

    worker = threading.Thread(
        target=_run_agent_background,
        kwargs={
            "run_id": run_id,
            "user_id": user["id"],
            "workspace_id": body.workspace_id,
            "goal": body.goal.strip(),
            "focus": body.focus,
            "files": files,
            "custom_rules": custom_rules,
            "dismissed_notes": dismissed_notes,
        },
        daemon=True,
    )
    worker.start()
    return initial_payload


@app.post("/api/agent/runs/{run_id}/clarify")
def reply_to_clarification(
    run_id: str,
    body: ClarificationReplyRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with db_session() as conn:
        run_row = conn.execute(
            "SELECT * FROM agent_runs WHERE id = ? AND user_id = ?",
            (run_id, user["id"]),
        ).fetchone()
        if not run_row:
            raise HTTPException(status_code=404, detail="Agent run not found.")
        if run_row["status"] != "needs_clarification":
            raise HTTPException(status_code=400, detail="This run is not waiting for clarification.")
        ws = conn.execute("SELECT files_json FROM workspaces WHERE id = ?", (run_row["workspace_id"],)).fetchone()
        files = json.loads(ws["files_json"])
        history = json.loads(run_row["history_json"])
        trace = json.loads(run_row["trace_json"])
        conn.execute(
            "UPDATE agent_runs SET status = 'running', clarification_question = NULL, updated_at = ? WHERE id = ?",
            (utc_now(), run_id),
        )
        updated_row = conn.execute("SELECT * FROM agent_runs WHERE id = ?", (run_id,)).fetchone()
        initial_payload = _hydrate_run(conn, updated_row)

    worker = threading.Thread(
        target=_run_agent_background,
        kwargs={
            "run_id": run_id,
            "user_id": user["id"],
            "workspace_id": run_row["workspace_id"],
            "goal": run_row["goal"],
            "focus": run_row["focus"],
            "files": files,
            "existing_history": history,
            "existing_trace": trace,
            "clarification_answer": body.answer.strip(),
        },
        daemon=True,
    )
    worker.start()
    return initial_payload


@app.post("/api/agent/runs/{run_id}/cancel")
def cancel_agent_run(run_id: str, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM agent_runs WHERE id = ? AND user_id = ?",
            (run_id, user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Agent run not found.")
        if row["status"] == "running":
            conn.execute(
                "UPDATE agent_runs SET status = 'cancelled', summary = 'Cancelled by user.', updated_at = ? WHERE id = ?",
                (utc_now(), run_id),
            )
            log_audit(conn, user["id"], "agent_run_cancelled", {"run_id": run_id}, run_id=run_id)
        updated = conn.execute("SELECT * FROM agent_runs WHERE id = ?", (run_id,)).fetchone()
        return _hydrate_run(conn, updated)


@app.get("/api/agent/runs")
def list_runs(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT r.*, w.name AS workspace_name
            FROM agent_runs r
            JOIN workspaces w ON w.id = r.workspace_id
            WHERE r.user_id = ?
            ORDER BY r.created_at DESC
            LIMIT 30
            """,
            (user["id"],),
        ).fetchall()
        runs = []
        for row in rows:
            hydrated = _hydrate_run(conn, row)
            hydrated["workspace_name"] = row["workspace_name"]
            runs.append(hydrated)
        return {"runs": runs}


@app.get("/api/agent/runs/{run_id}")
def get_run(run_id: str, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM agent_runs WHERE id = ? AND user_id = ?",
            (run_id, user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Agent run not found.")
        return _hydrate_run(conn, row)


# --- User Approval Gates for Write Actions ---

@app.post("/api/actions/{action_id}/decide")
async def decide_action(
    action_id: str,
    body: ApprovalDecisionRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with db_session() as conn:
        action = conn.execute(
            "SELECT * FROM pending_actions WHERE id = ? AND user_id = ?",
            (action_id, user["id"]),
        ).fetchone()
        if not action:
            raise HTTPException(status_code=404, detail="Pending action not found.")
        if action["status"] != "pending":
            raise HTTPException(status_code=400, detail=f"Action already decided ({action['status']}).")
        ws = conn.execute(
            "SELECT source_type, repo_url FROM workspaces WHERE id = ?",
            (action["workspace_id"],),
        ).fetchone()

    now = utc_now()
    if body.decision == "reject":
        with db_session() as conn:
            conn.execute(
                """
                UPDATE pending_actions
                SET status = 'rejected', decision_comment = ?, execution_result = ?, decided_at = ?
                WHERE id = ?
                """,
                (body.comment, "Rejected by engineer — no write performed.", now, action_id),
            )
            log_audit(
                conn,
                user["id"],
                "write_action_rejected",
                {"action_id": action_id, "target_path": action["target_path"], "comment": body.comment},
                run_id=action["run_id"],
            )
        return {"id": action_id, "status": "rejected", "execution_result": "Rejected by engineer."}

    # Approved -> Execute safely!
    exec_result = ""
    if action["action_type"] == "create_github_issue" and ws and ws["repo_url"] and settings.GITHUB_TOKEN:
        owner, repo = parse_github_owner_repo(ws["repo_url"])
        async with httpx.AsyncClient(timeout=15.0) as client:
            gh_resp = await client.post(
                f"https://api.github.com/repos/{owner}/{repo}/issues",
                headers={
                    "Accept": "application/vnd.github+json",
                    "Authorization": f"Bearer {settings.GITHUB_TOKEN}",
                    "User-Agent": "CodeGuard-AI-Hackathon-Agent",
                },
                json={"title": action["title"], "body": action["content"]},
            )
            if gh_resp.status_code in (200, 201):
                issue_url = gh_resp.json().get("html_url", "")
                exec_result = f"Created GitHub issue: {issue_url}"
            else:
                raise HTTPException(
                    status_code=502,
                    detail=f"GitHub issue creation failed ({gh_resp.status_code}): {gh_resp.text[:200]}",
                )
    else:
        rel_target = sanitize_rel_path(action["target_path"])
        out_dir = settings.STAGED_OUTPUT_DIR / action["workspace_id"]
        out_path = (out_dir / rel_target).resolve()
        if not str(out_path).startswith(str(out_dir.resolve())):
            raise HTTPException(status_code=400, detail="Unsafe target output path.")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(action["content"], encoding="utf-8")
        exec_result = f"Applied to staged workspace output: {rel_target} (ready for download)."

    with db_session() as conn:
        conn.execute(
            """
            UPDATE pending_actions
            SET status = 'approved', decision_comment = ?, execution_result = ?, decided_at = ?
            WHERE id = ?
            """,
            (body.comment, exec_result, now, action_id),
        )
        # Update parent run status if no remaining pending actions
        remaining = conn.execute(
            "SELECT COUNT(*) AS cnt FROM pending_actions WHERE run_id = ? AND status = 'pending'",
            (action["run_id"],),
        ).fetchone()["cnt"]
        if remaining == 0:
            conn.execute(
                "UPDATE agent_runs SET status = 'completed', updated_at = ? WHERE id = ? AND status = 'awaiting_approval'",
                (now, action["run_id"]),
            )
        log_audit(
            conn,
            user["id"],
            "write_action_approved",
            {"action_id": action_id, "target_path": action["target_path"], "result": exec_result},
            run_id=action["run_id"],
        )

    return {"id": action_id, "status": "approved", "execution_result": exec_result}


@app.get("/api/actions/{action_id}/download")
def download_approved_artifact(
    action_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> PlainTextResponse:
    with db_session() as conn:
        action = conn.execute(
            "SELECT * FROM pending_actions WHERE id = ? AND user_id = ?",
            (action_id, user["id"]),
        ).fetchone()
    if not action or action["status"] != "approved":
        raise HTTPException(status_code=404, detail="Approved artifact not found.")
    filename = Path(action["target_path"]).name
    return PlainTextResponse(
        content=action["content"],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/agent/runs/{run_id}/download-bundle")
def download_repaired_bundle(
    run_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    """Bundle all approved repaired/generated files from a run into a downloadable zip."""
    with db_session() as conn:
        actions = conn.execute(
            """
            SELECT target_path, content
            FROM pending_actions
            WHERE run_id = ? AND user_id = ? AND status = 'approved' AND action_type != 'create_github_issue'
            ORDER BY created_at ASC
            """,
            (run_id, user["id"]),
        ).fetchall()
    if not actions:
        raise HTTPException(status_code=404, detail="No approved files available to bundle for this run.")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in actions:
            arcname = sanitize_rel_path(item["target_path"])
            zf.writestr(arcname, item["content"])
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="codeguard-repaired-{run_id[:8]}.zip"'},
    )


@app.post("/api/agent/runs/{run_id}/findings/dismiss")
def dismiss_finding(
    run_id: str,
    body: FindingDismissRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with db_session() as conn:
        run_row = conn.execute(
            "SELECT id, workspace_id FROM agent_runs WHERE id = ? AND user_id = ?",
            (run_id, user["id"]),
        ).fetchone()
        if not run_row:
            raise HTTPException(status_code=404, detail="Agent run not found.")
        conn.execute(
            """
            INSERT INTO finding_feedback (id, run_id, workspace_id, user_id, finding_id, finding_title, reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id, finding_id) DO UPDATE SET reason = excluded.reason, created_at = excluded.created_at
            """,
            (
                str(uuid.uuid4()),
                run_id,
                run_row["workspace_id"],
                user["id"],
                body.finding_id,
                body.finding_title,
                body.reason,
                utc_now(),
            ),
        )
        log_audit(
            conn,
            user["id"],
            "finding_dismissed",
            {"finding_id": body.finding_id, "title": body.finding_title, "reason": body.reason},
            run_id=run_id,
        )
    return {"run_id": run_id, "finding_id": body.finding_id, "reason": body.reason}


@app.get("/api/agent/runs/{run_id}/export-report")
def export_markdown_report(
    run_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> PlainTextResponse:
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT r.*, w.name AS workspace_name
            FROM agent_runs r
            JOIN workspaces w ON w.id = r.workspace_id
            WHERE r.id = ? AND r.user_id = ?
            """,
            (run_id, user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Agent run not found.")
        run_data = _hydrate_run(conn, row)

    lines = [
        f"# CodeGuard AI Engineering Report — {row['workspace_name']}",
        "",
        f"- **Run ID:** `{run_data['id']}`",
        f"- **Status:** `{run_data['status']}`",
        f"- **Goal:** {run_data['goal']}",
        "",
        "## Executive Summary",
        run_data["summary"] or "_No summary recorded._",
        "",
        f"## Findings ({len(run_data['findings'])})",
        "",
    ]
    dismissed = run_data.get("dismissed_findings", {})
    for f in run_data["findings"]:
        tag = f" *(Dismissed: {dismissed[f['id']]})*" if f["id"] in dismissed else ""
        lines.append(f"### [{f['severity'].upper()}] {f['title']}{tag}")
        lines.append(f"- **Category:** `{f['category']}`")
        lines.append(f"- **Details:** {f['description']}")
        lines.append(f"- **Suggested Fix:** {f['suggested_fix']}")
        for ev in f.get("evidence", []):
            lines.append(f"- **Evidence:** `{ev['file']}:L{ev['start_line']}-L{ev['end_line']}`")
        lines.append("")

    lines.append(f"## Proposed Write Actions ({len(run_data['pending_actions'])})")
    lines.append("")
    for a in run_data["pending_actions"]:
        lines.append(f"- **{a['title']}** (`{a['action_type']}` → `{a['target_path']}`) — **{a['status']}**")

    return PlainTextResponse(
        content="\n".join(lines),
        headers={"Content-Disposition": f'attachment; filename="codeguard-report-{run_id[:8]}.md"'},
    )


@app.get("/api/audit-logs")
def get_audit_logs(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_logs WHERE user_id = ? ORDER BY created_at DESC LIMIT 60",
            (user["id"],),
        ).fetchall()
    return {
        "logs": [
            {
                "id": r["id"],
                "run_id": r["run_id"],
                "event_type": r["event_type"],
                "details": json.loads(r["details_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    }
