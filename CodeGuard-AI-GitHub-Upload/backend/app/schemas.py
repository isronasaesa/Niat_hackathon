"""Pydantic schemas for requests, responses, tool inputs/outputs, and structured agent results."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)


class AuthResponse(BaseModel):
    token: str
    user: dict[str, Any]


class GitHubConnectRequest(BaseModel):
    repo_url: str = Field(..., min_length=3, max_length=300)
    branch: str | None = Field(default=None, max_length=100)

    @field_validator("repo_url")
    @classmethod
    def validate_repo_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Repository URL or owner/repo is required.")
        return cleaned


class AgentRunRequest(BaseModel):
    workspace_id: str = Field(..., min_length=3, max_length=64)
    goal: str = Field(..., min_length=2, max_length=2000)
    focus: Literal["auto", "security_review", "generate_tests", "bug_triage", "documentation"] = "auto"


class WorkspaceRulesRequest(BaseModel):
    custom_rules: str = Field(default="", max_length=2000)


class FindingDismissRequest(BaseModel):
    finding_id: str = Field(..., min_length=1, max_length=64)
    finding_title: str = Field(default="", max_length=200)
    reason: Literal["false_positive", "intended", "wont_fix"] = "false_positive"


class ClarificationReplyRequest(BaseModel):
    answer: str = Field(..., min_length=1, max_length=1000)


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    comment: str = Field(default="", max_length=500)


# --- Tool input validation schemas ---

class ListRepoFilesInput(BaseModel):
    directory: str = Field(default="", max_length=250)


class ReadFileLinesInput(BaseModel):
    file_path: str = Field(..., min_length=1, max_length=300)
    start_line: int = Field(default=1, ge=1, le=50000)
    end_line: int = Field(default=120, ge=1, le=50000)


class SearchCodeInput(BaseModel):
    query: str = Field(..., min_length=1, max_length=120)
    file_extension: str = Field(default="", max_length=20)


class StaticScanInput(BaseModel):
    file_path: str = Field(default="", max_length=300)


class ProposeWriteActionInput(BaseModel):
    action_type: Literal[
        "create_test_file",
        "create_doc_file",
        "propose_patch",
        "repair_source_file",
        "create_github_issue",
    ]
    target_path: str = Field(..., min_length=1, max_length=300)
    title: str = Field(..., min_length=3, max_length=160)
    rationale: str = Field(..., min_length=5, max_length=600)
    content: str = Field(..., min_length=1, max_length=60000)
    evidence_files: list[str] = Field(default_factory=list)


class ProposeRepairedFileInput(BaseModel):
    file_path: str = Field(..., min_length=1, max_length=300)
    title: str = Field(..., min_length=3, max_length=160)
    summary_of_fixes: str = Field(..., min_length=5, max_length=600)
    repaired_content: str = Field(..., min_length=1, max_length=60000)
    evidence_files: list[str] = Field(default_factory=list)


# --- Structured output schemas ---

class EvidenceRef(BaseModel):
    file: str
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    snippet: str = ""


class FindingItem(BaseModel):
    id: str
    category: Literal["security", "bug", "test", "documentation", "devops"]
    severity: Literal["critical", "high", "medium", "low", "info"]
    title: str
    description: str
    suggested_fix: str
    evidence: list[EvidenceRef] = Field(default_factory=list)


class AgentStructuredOutput(BaseModel):
    status: Literal["completed", "needs_clarification"]
    summary: str
    clarification_question: str | None = None
    plan: list[str] = Field(default_factory=list)
    findings: list[FindingItem] = Field(default_factory=list)
    generated_artifacts: list[dict[str, str]] = Field(default_factory=list)
