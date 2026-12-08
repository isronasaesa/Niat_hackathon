"""Real code-inspection, static analysis, and gated write-proposal tools for the agent."""

from __future__ import annotations

import ast
import json
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from .db import db_session, log_audit, utc_now
from .repo_loader import sanitize_rel_path
from .schemas import (
    ListRepoFilesInput,
    ProposeRepairedFileInput,
    ProposeWriteActionInput,
    ReadFileLinesInput,
    SearchCodeInput,
    StaticScanInput,
)

# Deterministic static rules covering Python, C++, Java, Bash, and JS/TS
STATIC_RULES: list[dict[str, Any]] = [
    {
        "id": "SEC-HARDCODED-SECRET",
        "severity": "critical",
        "category": "security",
        "pattern": re.compile(
            r"""(?i)(api[_-]?key|secret|password|passwd|token|jwt_secret)\s*[:=]\s*["'][^"']{6,}["']"""
        ),
        "message": "Potential hardcoded secret or credential literal.",
        "fix": "Move secrets to backend environment variables (os.getenv / System.getenv) and load from .env.",
    },
    {
        "id": "SEC-SQL-INJECTION",
        "severity": "critical",
        "category": "security",
        "pattern": re.compile(
            r"""(?i)(execute|query|prepareStatement|createStatement)\s*\(\s*(?:f["']|["'][^"']*["']\s*[+%])"""
        ),
        "message": "String interpolation/concatenation inside SQL execution risks SQL injection.",
        "fix": "Use parameterized queries / prepared statements instead of formatting SQL strings.",
    },
    {
        "id": "SEC-SHELL-INJECTION",
        "severity": "high",
        "category": "security",
        "pattern": re.compile(r"""(shell\s*=\s*True|os\.system\(|eval\s*\(|Runtime\.getRuntime\(\)\.exec)"""),
        "message": "Unsafe shell/code execution call that may allow command injection.",
        "fix": "Pass argument arrays with shell=False or validate/allowlist inputs strictly.",
    },
    {
        "id": "CPP-UNSAFE-MEMORY",
        "severity": "high",
        "category": "security",
        "extensions": {".c", ".cpp", ".cc", ".cxx", ".h", ".hpp"},
        "pattern": re.compile(r"""\b(strcpy|strcat|sprintf|gets)\s*\("""),
        "message": "Unbounded C/C++ buffer function can cause buffer overflow.",
        "fix": "Replace with bounded alternatives (strncpy, snprintf, std::string, or std::span).",
    },
    {
        "id": "BASH-UNQUOTED-RM",
        "severity": "high",
        "category": "security",
        "extensions": {".sh", ".bash"},
        "pattern": re.compile(r"""rm\s+-rf\s+\$|\bcurl\s+[^|\n]*\|\s*(?:ba)?sh"""),
        "message": "Dangerous Bash pattern (unquoted variable in rm -rf or piping curl directly to shell).",
        "fix": "Quote variables (`\"$VAR\"`), guard with `set -euo pipefail`, and verify checksums before execution.",
    },
    {
        "id": "BUG-BARE-EXCEPT",
        "severity": "medium",
        "category": "bug",
        "extensions": {".py"},
        "pattern": re.compile(r"""^\s*except\s*:\s*$"""),
        "message": "Bare `except:` catches SystemExit/KeyboardInterrupt and hides real errors.",
        "fix": "Catch specific exception classes (e.g., `except ValueError as exc:`) and log context.",
    },
]


@dataclass
class ToolExecutionResult:
    ok: bool
    data: dict[str, Any]
    duration_ms: int
    paused_for_approval: bool = False
    pending_action: dict[str, Any] | None = None


def _python_ast_checks(file_path: str, content: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if not file_path.endswith(".py"):
        return findings
    try:
        tree = ast.parse(content)
    except SyntaxError as exc:
        findings.append(
            {
                "rule_id": "PY-SYNTAX-ERROR",
                "severity": "high",
                "category": "bug",
                "file": file_path,
                "start_line": exc.lineno or 1,
                "end_line": exc.lineno or 1,
                "message": f"Python syntax error: {exc.msg}",
                "snippet": (content.splitlines()[(exc.lineno or 1) - 1] if content.splitlines() else ""),
                "fix": "Fix the syntax error so the module can compile and run tests.",
            }
        )
        return findings

    for node in ast.walk(tree):
        # Detect mutable default args in Python functions
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in node.args.defaults + node.args.kw_defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    lines = content.splitlines()
                    line_no = getattr(node, "lineno", 1)
                    findings.append(
                        {
                            "rule_id": "PY-MUTABLE-DEFAULT",
                            "severity": "medium",
                            "category": "bug",
                            "file": file_path,
                            "start_line": line_no,
                            "end_line": line_no,
                            "message": f"Function '{node.name}' uses a mutable default argument.",
                            "snippet": lines[line_no - 1] if 0 < line_no <= len(lines) else "",
                            "fix": "Use `None` as the default and initialize a new list/dict inside the function.",
                        }
                    )
    return findings


def _queue_pending_action(
    *,
    action_type: str,
    target_path: str,
    title: str,
    rationale: str,
    content: str,
    evidence_files: list[str],
    user_id: str,
    workspace_id: str,
    run_id: str,
    started: float,
) -> ToolExecutionResult:
    """Persist a pending write action for explicit user approval without running it."""
    rel_target = sanitize_rel_path(target_path)
    action_id = str(uuid.uuid4())
    created_at = utc_now()

    action_record = {
        "id": action_id,
        "run_id": run_id,
        "user_id": user_id,
        "workspace_id": workspace_id,
        "action_type": action_type,
        "target_path": rel_target,
        "title": title,
        "rationale": rationale,
        "content": content,
        "evidence_files": evidence_files,
        "status": "pending",
        "created_at": created_at,
    }

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO pending_actions (
                id, run_id, user_id, workspace_id, action_type, target_path,
                title, rationale, content, evidence_json, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                action_id,
                run_id,
                user_id,
                workspace_id,
                action_type,
                rel_target,
                title,
                rationale,
                content,
                json.dumps(evidence_files),
                "pending",
                created_at,
            ),
        )
        log_audit(
            conn,
            user_id,
            "write_action_proposed",
            {
                "action_id": action_id,
                "action_type": action_type,
                "target_path": rel_target,
                "title": title,
            },
            run_id=run_id,
        )

    elapsed = int((time.perf_counter() - started) * 1000)
    return ToolExecutionResult(
        ok=True,
        data={
            "status": "awaiting_user_approval",
            "action_id": action_id,
            "message": (
                f"Write action '{title}' ({action_type} -> {rel_target}) has been queued "
                "for explicit user approval. Do NOT assume it has been applied yet."
            ),
        },
        duration_ms=elapsed,
        paused_for_approval=True,
        pending_action=action_record,
    )


def execute_tool(
    tool_name: str,
    raw_args: dict[str, Any],
    files: dict[str, str],
    user_id: str,
    workspace_id: str,
    run_id: str,
) -> ToolExecutionResult:
    """Validate tool inputs with Pydantic and execute the requested workspace tool."""
    started = time.perf_counter()

    try:
        if tool_name == "list_repo_files":
            args = ListRepoFilesInput(**(raw_args or {}))
            prefix = args.directory.strip().lstrip("/").replace("\\", "/")
            matched = []
            for path in sorted(files.keys()):
                if prefix and not path.startswith(prefix):
                    continue
                lines = files[path].splitlines()
                matched.append({"file": path, "lines": len(lines), "bytes": len(files[path].encode("utf-8"))})
            elapsed = int((time.perf_counter() - started) * 1000)
            return ToolExecutionResult(
                ok=True,
                data={"total_files": len(matched), "files": matched},
                duration_ms=elapsed,
            )

        if tool_name == "read_file_lines":
            args = ReadFileLinesInput(**(raw_args or {}))
            try:
                rel_path = sanitize_rel_path(args.file_path)
            except ValueError as exc:
                raise ValueError(str(exc)) from exc

            if rel_path not in files:
                # Helpful fallback suggestion for the agent
                candidates = [f for f in files if rel_path.lower() in f.lower() or f.lower().endswith(rel_path.lower())]
                elapsed = int((time.perf_counter() - started) * 1000)
                return ToolExecutionResult(
                    ok=False,
                    data={
                        "error": f"File '{rel_path}' not found in workspace.",
                        "suggested_matches": candidates[:5],
                    },
                    duration_ms=elapsed,
                )

            all_lines = files[rel_path].splitlines()
            start = max(1, args.start_line)
            end = min(len(all_lines), max(start, args.end_line))
            numbered = [f"{idx}: {all_lines[idx - 1]}" for idx in range(start, end + 1)]
            elapsed = int((time.perf_counter() - started) * 1000)
            return ToolExecutionResult(
                ok=True,
                data={
                    "file": rel_path,
                    "total_lines": len(all_lines),
                    "start_line": start,
                    "end_line": end,
                    "numbered_content": "\n".join(numbered),
                },
                duration_ms=elapsed,
            )

        if tool_name == "search_code":
            args = SearchCodeInput(**(raw_args or {}))
            query_lower = args.query.lower()
            ext = args.file_extension.strip().lower()
            matches: list[dict[str, Any]] = []

            for path in sorted(files.keys()):
                if ext and not path.lower().endswith(ext):
                    continue
                for line_no, line in enumerate(files[path].splitlines(), start=1):
                    if query_lower in line.lower():
                        matches.append(
                            {
                                "file": path,
                                "line": line_no,
                                "text": line.strip()[:220],
                            }
                        )
                        if len(matches) >= 40:
                            break
                if len(matches) >= 40:
                    break

            elapsed = int((time.perf_counter() - started) * 1000)
            return ToolExecutionResult(
                ok=True,
                data={"query": args.query, "match_count": len(matches), "matches": matches},
                duration_ms=elapsed,
            )

        if tool_name == "run_static_scan":
            args = StaticScanInput(**(raw_args or {}))
            target_files = sorted(files.keys())
            if args.file_path.strip():
                rel = sanitize_rel_path(args.file_path)
                if rel not in files:
                    elapsed = int((time.perf_counter() - started) * 1000)
                    return ToolExecutionResult(
                        ok=False,
                        data={"error": f"Cannot scan missing file '{rel}'."},
                        duration_ms=elapsed,
                    )
                target_files = [rel]

            findings: list[dict[str, Any]] = []
            for path in target_files:
                content = files[path]
                ext = "." + path.rsplit(".", 1)[-1].lower() if "." in path else ""
                lines = content.splitlines()
                for line_no, line in enumerate(lines, start=1):
                    for rule in STATIC_RULES:
                        allowed_exts = rule.get("extensions")
                        if allowed_exts and ext not in allowed_exts:
                            continue
                        if rule["pattern"].search(line):
                            findings.append(
                                {
                                    "rule_id": rule["id"],
                                    "severity": rule["severity"],
                                    "category": rule["category"],
                                    "file": path,
                                    "start_line": line_no,
                                    "end_line": line_no,
                                    "message": rule["message"],
                                    "snippet": line.strip()[:220],
                                    "fix": rule["fix"],
                                }
                            )
                findings.extend(_python_ast_checks(path, content))

            elapsed = int((time.perf_counter() - started) * 1000)
            return ToolExecutionResult(
                ok=True,
                data={
                    "scanned_files": len(target_files),
                    "issue_count": len(findings),
                    "findings": findings[:50],
                },
                duration_ms=elapsed,
            )

        if tool_name == "propose_write_action":
            args = ProposeWriteActionInput(**(raw_args or {}))
            return _queue_pending_action(
                action_type=args.action_type,
                target_path=args.target_path,
                title=args.title,
                rationale=args.rationale,
                content=args.content,
                evidence_files=args.evidence_files,
                user_id=user_id,
                workspace_id=workspace_id,
                run_id=run_id,
                started=started,
            )

        if tool_name == "propose_repaired_file":
            args = ProposeRepairedFileInput(**(raw_args or {}))
            return _queue_pending_action(
                action_type="repair_source_file",
                target_path=args.file_path,
                title=args.title,
                rationale=args.summary_of_fixes,
                content=args.repaired_content,
                evidence_files=args.evidence_files,
                user_id=user_id,
                workspace_id=workspace_id,
                run_id=run_id,
                started=started,
            )

        elapsed = int((time.perf_counter() - started) * 1000)
        return ToolExecutionResult(
            ok=False,
            data={"error": f"Unknown tool '{tool_name}'."},
            duration_ms=elapsed,
        )

    except (ValidationError, ValueError) as exc:
        elapsed = int((time.perf_counter() - started) * 1000)
        return ToolExecutionResult(
            ok=False,
            data={"error": f"Tool input validation failed: {exc}"},
            duration_ms=elapsed,
        )


GEMINI_TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "name": "list_repo_files",
        "description": "List all source files in the connected codebase along with line counts and byte sizes.",
        "parameters": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Optional directory prefix filter, or empty string for all files.",
                }
            },
        },
    },
    {
        "type": "function",
        "name": "read_file_lines",
        "description": "Read numbered source lines from a specific file. Always use this before citing line-number evidence.",
        "parameters": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Relative file path in the repo."},
                "start_line": {"type": "integer", "description": "1-based starting line number."},
                "end_line": {"type": "integer", "description": "1-based ending line number."},
            },
            "required": ["file_path"],
        },
    },
    {
        "type": "function",
        "name": "search_code",
        "description": "Search for a symbol, function name, import, or pattern across all repo files.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Case-insensitive search text."},
                "file_extension": {"type": "string", "description": "Optional extension filter like .py or .cpp."},
            },
            "required": ["query"],
        },
    },
    {
        "type": "function",
        "name": "run_static_scan",
        "description": "Run deterministic static security & bug rules (hardcoded secrets, SQLi, shell injection, C++ buffer checks, Python AST) across one file or the whole repo.",
        "parameters": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Optional single file path, or empty string to scan all files."}
            },
        },
    },
    {
        "type": "function",
        "name": "propose_write_action",
        "description": (
            "Propose a write action (creating unit tests, documentation, a fix patch, repaired file, or GitHub issue). "
            "NEVER runs automatically: queues the proposal for explicit human approval in the UI."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action_type": {
                    "type": "string",
                    "enum": [
                        "create_test_file",
                        "create_doc_file",
                        "propose_patch",
                        "repair_source_file",
                        "create_github_issue",
                    ],
                },
                "target_path": {"type": "string", "description": "Target file path or issue slug."},
                "title": {"type": "string", "description": "Short human-readable title of the write action."},
                "rationale": {"type": "string", "description": "Why this change is recommended and what files/lines support it."},
                "content": {"type": "string", "description": "Full file content, patch, or issue body to apply upon approval."},
                "evidence_files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of file:line strings used as evidence.",
                },
            },
            "required": ["action_type", "target_path", "title", "rationale", "content"],
        },
    },
    {
        "type": "function",
        "name": "propose_repaired_file",
        "description": (
            "Propose a complete, modified, and repaired source file with all detected bugs and vulnerabilities fixed. "
            "Always provide the full runnable file content (not a partial snippet). Queued for user approval before download."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Exact relative file path being repaired (e.g. billing_api.py)."},
                "title": {"type": "string", "description": "Short title summarizing the repaired file."},
                "summary_of_fixes": {"type": "string", "description": "Concise summary of the bugs/vulnerabilities fixed."},
                "repaired_content": {"type": "string", "description": "Complete, valid, repaired source code for the entire file."},
                "evidence_files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of file:line strings citing the original issues.",
                },
            },
            "required": ["file_path", "title", "summary_of_fixes", "repaired_content"],
        },
    },
]
