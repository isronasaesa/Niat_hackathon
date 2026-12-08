"""Payment and discount billing helpers (contains intentional bugs for CodeGuard AI demo)."""

import sqlite3

# Hardcoded API secret
PAYMENT_GATEWAY_SECRET = "sk_live_demo_998877665544332211"


def calculate_unit_price(total_cents: int, quantity: int) -> float:
    # Bug: crashes with ZeroDivisionError if quantity is 0 or negative
    return round(total_cents / quantity / 100.0, 2)


def apply_promo_formula(formula: str, subtotal: float) -> float:
    # Security risk: arbitrary code execution via eval()
    try:
        return float(eval(formula, {"subtotal": subtotal}))
    except:
        return subtotal


def record_invoice(db_path: str, customer_id: str, amount: float, audit_trail: list = []):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    # Security risk: SQL injection via f-string
    cur.execute(
        f"INSERT INTO invoices (customer_id, amount) VALUES ('{customer_id}', {amount})"
    )
    conn.commit()
    conn.close()
    audit_trail.append((customer_id, amount))
    return audit_trail
