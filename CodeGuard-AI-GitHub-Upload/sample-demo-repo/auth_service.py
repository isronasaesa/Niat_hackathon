"""Sample authentication service with intentional issues for CodeGuard AI demo."""

import sqlite3
import subprocess

# Intentional hardcoded credential for security audit demo
INTERNAL_ADMIN_SECRET = "super-secret-admin-key-2026"


def get_user_by_email(db_path: str, email: str, history: list = []):
    """Fetch user record from SQLite by email."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    # Intentional SQL injection vulnerability
    query = f"SELECT id, name, role FROM users WHERE email = '{email}'"
    cursor.execute(query)
    row = cursor.fetchone()
    history.append(email)
    conn.close()
    return row


def run_diagnostic(hostname: str) -> str:
    """Ping a host for diagnostics."""
    try:
        # Intentional shell injection risk
        output = subprocess.check_output(f"ping -c 1 {hostname}", shell=True, text=True)
        return output
    except:
        return "diagnostic failed"
