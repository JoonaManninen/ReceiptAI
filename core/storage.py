import csv
import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from core.schemas import Receipt

DB_PATH = Path("receipts.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS receipts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_hash TEXT UNIQUE NOT NULL,
                source_file TEXT NOT NULL,
                merchant_name TEXT NOT NULL,
                receipt_date TEXT NOT NULL,
                currency TEXT NOT NULL,
                category TEXT NOT NULL,
                subtotal_excl_vat REAL,
                vat_total REAL,
                grand_total REAL NOT NULL,
                needs_review INTEGER NOT NULL DEFAULT 0,
                raw_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def compute_file_hash(file_path: str | Path) -> str:
    return hashlib.sha256(Path(file_path).read_bytes()).hexdigest()


def get_by_hash(file_hash: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM receipts WHERE file_hash = ?", (file_hash,)).fetchone()
        return dict(row) if row else None


def save_receipt(
    file_hash: str,
    source_file: str,
    receipt: Receipt,
    needs_review: bool = False,
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO receipts (
                file_hash, source_file, merchant_name, receipt_date,
                currency, category, subtotal_excl_vat, vat_total,
                grand_total, needs_review, raw_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                file_hash,
                source_file,
                receipt.merchant_name,
                receipt.receipt_date,
                receipt.currency,
                receipt.category,
                receipt.subtotal_excl_vat,
                receipt.vat_total,
                receipt.grand_total,
                int(needs_review),
                receipt.model_dump_json(),
            ),
        )
        return cur.lastrowid


def list_receipts() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM receipts ORDER BY receipt_date DESC, id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def export_to_csv(output_path: str | Path = "expenses.csv") -> Path:
    rows = list_receipts()
    out = Path(output_path)
    fields = [
        "id",
        "receipt_date",
        "merchant_name",
        "category",
        "subtotal_excl_vat",
        "vat_total",
        "grand_total",
        "currency",
        "needs_review",
        "source_file",
    ]
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return out

def clear_all_receipts(db_path: Path = DB_PATH) -> int:
    """Deletes all saved receipts and resets the auto-increment ID counter."""
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute("DELETE FROM receipts")
        conn.execute("DELETE FROM sqlite_sequence WHERE name = 'receipts'")
        conn.commit()
        return cur.rowcount