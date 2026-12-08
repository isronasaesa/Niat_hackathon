"""End-to-end API tests for auth, workspace loading, repaired files, and zip bundle downloads."""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from app.db import db_session
from app.main import app
from app.tools import execute_tool


def test_auth_workspace_and_approval_flow():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        demo = client.post("/api/auth/demo")
        assert demo.status_code == 200
        token = demo.json()["token"]
        user_id = demo.json()["user"]["id"]
        headers = {"Authorization": f"Bearer {token}"}

        me = client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["user"]["email"] == "demo@codeguard.dev"

        ws = client.post("/api/workspaces/sample", headers=headers)
        assert ws.status_code == 200
        ws_data = ws.json()
        assert "auth_service.py" in ws_data["file_names"]
        assert "memory_cache.cpp" in ws_data["file_names"]
        assert "OrderProcessor.java" in ws_data["file_names"]
        assert "deploy.sh" in ws_data["file_names"]

        # Simulate a run proposing a repaired file, then approve and download both file and zip bundle
        run_id = "test-repair-run-1"
        with db_session() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO agent_runs (id, user_id, workspace_id, goal, focus, status, created_at, updated_at)
                VALUES (?, ?, ?, 'Repair auth_service.py', 'bug_triage', 'awaiting_approval', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')
                """,
                (run_id, user_id, ws_data["id"]),
            )

        repaired_code = 'def ok():\n    return "repaired"\n'
        tool_res = execute_tool(
            "propose_repaired_file",
            {
                "file_path": "auth_service.py",
                "title": "Fix SQL injection and secret handling in auth_service.py",
                "summary_of_fixes": "Parameterized SQL query and loaded secret from env.",
                "repaired_content": repaired_code,
                "evidence_files": ["auth_service.py:15-16"],
            },
            {},
            user_id,
            ws_data["id"],
            run_id,
        )
        assert tool_res.ok is True
        action_id = tool_res.pending_action["id"]

        decide = client.post(
            f"/api/actions/{action_id}/decide",
            headers=headers,
            json={"decision": "approve", "comment": "Looks good"},
        )
        assert decide.status_code == 200
        assert decide.json()["status"] == "approved"

        single_dl = client.get(f"/api/actions/{action_id}/download", headers=headers)
        assert single_dl.status_code == 200
        assert single_dl.text == repaired_code

        bundle_dl = client.get(f"/api/agent/runs/{run_id}/download-bundle", headers=headers)
        assert bundle_dl.status_code == 200
        with zipfile.ZipFile(io.BytesIO(bundle_dl.content)) as zf:
            assert "auth_service.py" in zf.namelist()
            assert zf.read("auth_service.py").decode("utf-8") == repaired_code

        rules_resp = client.patch(
            f"/api/workspaces/{ws_data['id']}/rules",
            headers=headers,
            json={"custom_rules": "Always use parameterized SQL."},
        )
        assert rules_resp.status_code == 200
        assert rules_resp.json()["custom_rules"] == "Always use parameterized SQL."

        run_detail = client.get(f"/api/agent/runs/{run_id}", headers=headers)
        assert run_detail.status_code == 200
        assert "INTERNAL_ADMIN_SECRET" in (run_detail.json()["pending_actions"][0]["original_content"] or "")

        dismiss_resp = client.post(
            f"/api/agent/runs/{run_id}/findings/dismiss",
            headers=headers,
            json={"finding_id": "F-1", "finding_title": "Sample item", "reason": "intended"},
        )
        assert dismiss_resp.status_code == 200

        report_resp = client.get(f"/api/agent/runs/{run_id}/export-report", headers=headers)
        assert report_resp.status_code == 200
        assert "CodeGuard AI Engineering Report" in report_resp.text

        logs = client.get("/api/audit-logs", headers=headers)
        assert logs.status_code == 200
        assert len(logs.json()["logs"]) >= 1
