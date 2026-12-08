"""Real code source loaders: GitHub REST API, uploaded files, and built-in multi-language sample repo."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Any

import httpx
from fastapi import HTTPException, UploadFile

from .config import SAMPLE_REPO_DIR, settings

ALLOWED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".cpp", ".cc", ".cxx", ".c", ".h", ".hpp",
    ".java", ".sh", ".bash", ".yml", ".yaml", ".json", ".md", ".sql", ".env.example",
    ".dockerfile", ".toml", ".txt", ".go", ".rs",
}

IGNORED_DIRS = {
    "node_modules", ".git", ".venv", "venv", "__pycache__", "dist", "build", "target", ".next",
}

GITHUB_REPO_RE = re.compile(
    r"^(?:https?://github\.com/)?([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)


def sanitize_rel_path(path: str) -> str:
    """Normalize relative path and block traversal attempts."""
    cleaned = path.replace("\\", "/").strip().lstrip("/")
    parts = [p for p in PurePosixPath(cleaned).parts if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise ValueError(f"Unsafe or empty file path: {path!r}")
    return "/".join(parts)


def is_supported_code_file(rel_path: str) -> bool:
    p = PurePosixPath(rel_path)
    if any(part in IGNORED_DIRS for part in p.parts):
        return False
    name_lower = p.name.lower()
    if name_lower in {"dockerfile", "makefile", "readme.md", "requirements.txt"}:
        return True
    return p.suffix.lower() in ALLOWED_EXTENSIONS


def load_sample_repo_files() -> dict[str, str]:
    """Load the built-in multi-language sample codebase from disk."""
    files: dict[str, str] = {}
    if not SAMPLE_REPO_DIR.exists():
        raise HTTPException(status_code=500, detail="Sample demo repository directory not found.")

    for path in sorted(SAMPLE_REPO_DIR.rglob("*")):
        if path.is_file():
            rel = sanitize_rel_path(str(path.relative_to(SAMPLE_REPO_DIR)))
            if is_supported_code_file(rel):
                files[rel] = path.read_text(encoding="utf-8", errors="replace")[:settings.MAX_FILE_BYTES]
    return files


async def load_uploaded_files(uploads: list[UploadFile]) -> dict[str, str]:
    """Read uploaded source files into a sanitized path -> content mapping."""
    if not uploads:
        raise HTTPException(status_code=400, detail="Please select at least one code file to upload.")

    files: dict[str, str] = {}
    for upload in uploads[:40]:
        filename = upload.filename or "untitled.txt"
        try:
            rel = sanitize_rel_path(filename)
        except ValueError:
            continue
        raw = await upload.read(settings.MAX_FILE_BYTES + 1)
        if len(raw) > settings.MAX_FILE_BYTES:
            raw = raw[:settings.MAX_FILE_BYTES]
        # Skip binary files
        if b"\x00" in raw:
            continue
        files[rel] = raw.decode("utf-8", errors="replace")

    if not files:
        raise HTTPException(
            status_code=400,
            detail="No readable text/code files were found in the upload.",
        )
    return files


def parse_github_owner_repo(repo_url: str) -> tuple[str, str]:
    match = GITHUB_REPO_RE.match(repo_url.strip())
    if not match:
        raise HTTPException(
            status_code=400,
            detail="Provide a valid GitHub URL (https://github.com/owner/repo) or owner/repo slug.",
        )
    return match.group(1), match.group(2)


async def fetch_github_repo_files(
    repo_url: str,
    branch: str | None = None,
    max_files: int = 30,
) -> dict[str, Any]:
    """Fetch repository files from GitHub REST API using backend-only credentials if configured."""
    owner, repo = parse_github_owner_repo(repo_url)
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "CodeGuard-AI-Hackathon-Agent",
    }
    if settings.GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"

    async with httpx.AsyncClient(timeout=20.0, headers=headers) as client:
        repo_resp = await client.get(f"https://api.github.com/repos/{owner}/{repo}")
        if repo_resp.status_code == 404:
            raise HTTPException(
                status_code=404,
                detail=f"Repository '{owner}/{repo}' not found or is private (set GITHUB_TOKEN in backend .env for private repos).",
            )
        if repo_resp.status_code == 403:
            raise HTTPException(
                status_code=429,
                detail="GitHub API rate limit reached. Upload files directly or add GITHUB_TOKEN to backend .env.",
            )
        if repo_resp.status_code >= 400:
            raise HTTPException(
                status_code=502,
                detail=f"GitHub API returned {repo_resp.status_code} while inspecting '{owner}/{repo}'.",
            )

        repo_meta = repo_resp.json()
        target_branch = branch or repo_meta.get("default_branch", "main")

        tree_resp = await client.get(
            f"https://api.github.com/repos/{owner}/{repo}/git/trees/{target_branch}",
            params={"recursive": "1"},
        )
        if tree_resp.status_code >= 400:
            raise HTTPException(
                status_code=400,
                detail=f"Could not read branch '{target_branch}' for '{owner}/{repo}'.",
            )

        tree_items = tree_resp.json().get("tree", [])
        candidate_blobs = [
            item
            for item in tree_items
            if item.get("type") == "blob"
            and (item.get("size") or 0) <= settings.MAX_FILE_BYTES
            and is_supported_code_file(item.get("path", ""))
        ]

        # Prioritize source code and README files first
        def priority_key(item: dict[str, Any]) -> tuple[int, str]:
            path = item.get("path", "")
            depth = path.count("/")
            is_readme = 0 if path.lower().endswith("readme.md") else 1
            return (depth, is_readme, path)

        selected = sorted(candidate_blobs, key=priority_key)[:max_files]
        files: dict[str, str] = {}

        for item in selected:
            rel = sanitize_rel_path(item["path"])
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{target_branch}/{rel}"
            file_resp = await client.get(raw_url)
            if file_resp.status_code == 200 and "\x00" not in file_resp.text:
                files[rel] = file_resp.text[:settings.MAX_FILE_BYTES]

        if not files:
            raise HTTPException(
                status_code=400,
                detail=f"No readable source files found in '{owner}/{repo}' ({target_branch}).",
            )

        return {
            "repo_slug": f"{owner}/{repo}",
            "repo_url": f"https://github.com/{owner}/{repo}",
            "branch": target_branch,
            "files": files,
            "total_blobs_seen": len(candidate_blobs),
        }
