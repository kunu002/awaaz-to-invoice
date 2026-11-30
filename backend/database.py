import sqlite3
from pathlib import Path
from typing import List, Dict, Any, Optional

DB_PATH = Path(__file__).parent / "awaaz_ledger.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ledger_rows (
                id TEXT PRIMARY KEY,
                item TEXT NOT NULL,
                qty REAL NOT NULL,
                unit_price REAL NOT NULL,
                total REAL NOT NULL,
                party TEXT NOT NULL,
                status TEXT NOT NULL,
                mode TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def list_rows() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        cur = conn.execute("SELECT * FROM ledger_rows ORDER BY rowid ASC")
        return [dict(r) for r in cur.fetchall()]


def insert_row(row: Dict[str, Any]) -> Dict[str, Any]:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO ledger_rows (id, item, qty, unit_price, total, party, status, mode, created_at)
            VALUES (:id, :item, :qty, :unit_price, :total, :party, :status, :mode, :created_at)
            """,
            row,
        )
        conn.commit()
    return row


def update_row(row_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        cur = conn.execute("SELECT * FROM ledger_rows WHERE id = ?", (row_id,))
        existing = cur.fetchone()
        if not existing:
            return None
        merged = dict(existing)
        merged.update(updates)
        merged["total"] = round(float(merged["qty"]) * float(merged["unit_price"]), 2)
        conn.execute(
            """
            UPDATE ledger_rows
            SET item=:item, qty=:qty, unit_price=:unit_price, total=:total,
                party=:party, status=:status, mode=:mode
            WHERE id=:id
            """,
            merged,
        )
        conn.commit()
    return merged


def delete_row(row_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM ledger_rows WHERE id = ?", (row_id,))
        conn.commit()
        return cur.rowcount > 0


def clear_rows() -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM ledger_rows")
        conn.commit()
