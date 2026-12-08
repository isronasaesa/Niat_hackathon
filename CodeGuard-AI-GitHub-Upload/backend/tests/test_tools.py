"""Unit tests for CodeGuard AI backend tools and safety checks."""

from __future__ import annotations

import pytest

from app.db import db_session, init_db
from app.repo_loader import parse_github_owner_repo, sanitize_rel_path
from app.tools import execute_tool


def test_sanitize_rel_path_blocks_traversal():
    assert sanitize_rel_path("src/app.py") == "src/app.py"
    with pytest.raises(ValueError):
        sanitize_rel_path("../secrets.env")
    with pytest.raises(ValueError):
        sanitize_rel_path("foo/../../bar.py")


def test_parse_github_owner_repo():
    assert parse_github_owner_repo("https://github.com/fastapi/fastapi") == ("fastapi", "fastapi")
    assert parse_github_owner_repo("pallets/flask.git") == ("pallets", "flask")


def test_static_scan_and_read_lines():
    sample_files = {
        "auth_service.py": (
            'API_KEY = "hardcoded-secret-123456"\n'
            'def load(cur, email, items=[]):\n'
            '    cur.execute(f"SELECT * FROM users WHERE email=\'{email}\'")\n'
        ),
        "cache.cpp": 'strcpy(buf, src);\n',
        "deploy.sh": 'rm -rf $TMP_DIR/*\n',
    }

    scan = execute_tool("run_static_scan", {}, sample_files, "u1", "w1", "r1")
    assert scan.ok is True
    rule_ids = {f["rule_id"] for f in scan.data["findings"]}
    assert "SEC-HARDCODED-SECRET" in rule_ids
    assert "SEC-SQL-INJECTION" in rule_ids
    assert "PY-MUTABLE-DEFAULT" in rule_ids
    assert "CPP-UNSAFE-MEMORY" in rule_ids
    assert "BASH-UNQUOTED-RM" in rule_ids

    lines = execute_tool(
        "read_file_lines",
        {"file_path": "auth_service.py", "start_line": 1, "end_line": 2},
        sample_files,
        "u1",
        "w1",
        "r1",
    )
    assert lines.ok is True
    assert "1: API_KEY" in lines.data["numbered_content"]


def test_propose_write_action_queues_for_approval():
    init_db()
    with db_session() as conn:
        user = conn.execute("SELECT id FROM users WHERE email = 'demo@codeguard.dev'").fetchone()
        user_id = user["id"]
        conn.execute(
            "INSERT OR IGNORE INTO workspaces (id, user_id, name, source_type, files_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("ws-test", user_id, "test", "sample", "{}", "2026-01-01T00:00:00Z"),
        )
        conn.execute(
            "INSERT OR IGNORE INTO agent_runs (id, user_id, workspace_id, goal, focus, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("run-test", user_id, "ws-test", "test", "auto", "running", "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
        )

    res = execute_tool(
        "propose_write_action",
        {
            "action_type": "create_test_file",
            "target_path": "tests/test_auth.py",
            "title": "Add auth unit tests",
            "rationale": "Verify SQL parameterization",
            "content": "def test_ok():\n    assert True\n",
            "evidence_files": ["auth_service.py:10"],
        },
        {},
        user_id,
        "ws-test",
        "run-test",
    )
    assert res.ok is True
    assert res.paused_for_approval is True
    assert res.pending_action is not None
    assert res.pending_action["status"] == "pending"
