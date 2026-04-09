"""
SQLite veritabanı — ölçüm geçmişi ve parti takibi.
WAL mode ile eşzamanlı erişim desteği.
"""

import sqlite3
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent.parent / "data" / "history.db"


def _get_connection() -> sqlite3.Connection:
    """Veritabanı bağlantısı al, tablolar yoksa oluştur."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    _ensure_tables(conn)
    return conn


def _ensure_tables(conn: sqlite3.Connection):
    """Tabloları oluştur (yoksa)."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_name TEXT UNIQUE NOT NULL,
            customer TEXT NOT NULL,
            fabric_type TEXT DEFAULT '',
            color_ref TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            batch_id TEXT NOT NULL,
            customer TEXT NOT NULL,
            formula TEXT NOT NULL,
            illuminant TEXT NOT NULL,
            zone_pair TEXT NOT NULL,
            de REAL NOT NULL,
            dl REAL NOT NULL,
            dc REAL NOT NULL,
            dh REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'pass',
            operator TEXT DEFAULT '',
            fabric_type TEXT DEFAULT '',
            color_ref TEXT DEFAULT '',
            notes TEXT DEFAULT ''
        );

        CREATE INDEX IF NOT EXISTS idx_measurements_batch ON measurements(batch_id);
        CREATE INDEX IF NOT EXISTS idx_measurements_customer ON measurements(customer);
        CREATE INDEX IF NOT EXISTS idx_measurements_timestamp ON measurements(timestamp);
    """)
    conn.commit()


# ──────────────────────────────────────────────
# Ölçüm Kaydetme
# ──────────────────────────────────────────────
def save_measurement(
    batch_id: str,
    customer: str,
    formula: str,
    illuminant: str,
    zone_pair: str,
    de: float,
    dl: float,
    dc: float,
    dh: float,
    status: str = "pass",
    operator: str = "",
    fabric_type: str = "",
    color_ref: str = "",
    notes: str = "",
):
    """Yeni ölçüm kaydı ekle."""
    conn = _get_connection()
    try:
        # Parti yoksa oluştur
        existing = conn.execute(
            "SELECT id FROM batches WHERE batch_name = ?", (batch_id,)
        ).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO batches (batch_name, customer, fabric_type, color_ref) VALUES (?, ?, ?, ?)",
                (batch_id, customer, fabric_type, color_ref),
            )

        conn.execute(
            """INSERT INTO measurements
            (batch_id, customer, formula, illuminant, zone_pair, de, dl, dc, dh, status, operator, fabric_type, color_ref, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (batch_id, customer, formula, illuminant, zone_pair, de, dl, dc, dh, status, operator, fabric_type, color_ref, notes),
        )
        conn.commit()
    finally:
        conn.close()


# ──────────────────────────────────────────────
# Ölçüm Sorgulama
# ──────────────────────────────────────────────
def get_history(
    customer: Optional[str] = None,
    batch_id: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = 500,
) -> list[dict]:
    """Ölçüm geçmişini filtrele ve döndür."""
    conn = _get_connection()
    try:
        query = "SELECT * FROM measurements WHERE 1=1"
        params = []

        if customer:
            query += " AND customer = ?"
            params.append(customer)
        if batch_id:
            query += " AND batch_id = ?"
            params.append(batch_id)
        if date_from:
            query += " AND timestamp >= ?"
            params.append(date_from)
        if date_to:
            query += " AND timestamp <= ?"
            params.append(date_to + " 23:59:59")

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_batch_list() -> list[dict]:
    """Tüm partilerin listesini döndür."""
    conn = _get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM batches ORDER BY created_at DESC"
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_batch_measurements(batch_id: str) -> list[dict]:
    """Belirli bir partinin tüm ölçümlerini döndür."""
    conn = _get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM measurements WHERE batch_id = ? ORDER BY timestamp ASC",
            (batch_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_trend_data(customer: Optional[str] = None, limit: int = 100) -> list[dict]:
    """Trend analizi için zaman serisi verisi döndür."""
    conn = _get_connection()
    try:
        query = """
            SELECT timestamp, batch_id, customer, formula, zone_pair,
                   de, dl, dc, dh, status
            FROM measurements
            WHERE 1=1
        """
        params = []
        if customer:
            query += " AND customer = ?"
            params.append(customer)

        query += " ORDER BY timestamp ASC LIMIT ?"
        params.append(limit)

        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_spc_alerts(customer: Optional[str] = None) -> list[dict]:
    """
    SPC uyarıları: 3 ardışık artan ΔE ölçümü varsa sapma tespit et.
    """
    data = get_trend_data(customer, limit=200)
    if len(data) < 3:
        return []

    alerts = []
    # Zone pair bazlı grupla
    from collections import defaultdict
    groups = defaultdict(list)
    for row in data:
        groups[row["zone_pair"]].append(row)

    for zone_pair, measurements in groups.items():
        de_values = [m["de"] for m in measurements]
        for i in range(2, len(de_values)):
            if de_values[i] > de_values[i - 1] > de_values[i - 2]:
                alerts.append({
                    "zone_pair": zone_pair,
                    "timestamp": measurements[i]["timestamp"],
                    "batch_id": measurements[i]["batch_id"],
                    "de_sequence": [de_values[i - 2], de_values[i - 1], de_values[i]],
                    "message": f"{zone_pair}: 3 ardışık artan ΔE tespit edildi "
                               f"({de_values[i-2]:.3f} → {de_values[i-1]:.3f} → {de_values[i]:.3f})",
                })
    return alerts


def get_statistics(customer: Optional[str] = None) -> dict:
    """Genel istatistikler."""
    conn = _get_connection()
    try:
        query = "SELECT COUNT(*) as total, AVG(de) as avg_de, MAX(de) as max_de, MIN(de) as min_de FROM measurements WHERE 1=1"
        params = []
        if customer:
            query += " AND customer = ?"
            params.append(customer)

        row = conn.execute(query, params).fetchone()

        pass_query = "SELECT COUNT(*) as pass_count FROM measurements WHERE status='pass'"
        if customer:
            pass_query += " AND customer = ?"
        pass_row = conn.execute(pass_query, params).fetchone()

        total = dict(row)["total"]
        pass_count = dict(pass_row)["pass_count"]

        return {
            "total": total,
            "pass_count": pass_count,
            "fail_count": total - pass_count,
            "pass_rate": (pass_count / total * 100) if total > 0 else 0,
            "avg_de": dict(row)["avg_de"] or 0,
            "max_de": dict(row)["max_de"] or 0,
            "min_de": dict(row)["min_de"] or 0,
        }
    finally:
        conn.close()
