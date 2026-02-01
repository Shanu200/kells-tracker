from __future__ import annotations
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional, Iterable, Dict, Any

DB_PATH = Path("data") / "keells.db"

def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH.as_posix(), check_same_thread=False)

def init_db() -> None:
    con = connect()
    cur = con.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS products (
        product_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        url TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS price_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id TEXT NOT NULL,
        price_lkr REAL NOT NULL,
        recorded_at TEXT NOT NULL,
        FOREIGN KEY(product_id) REFERENCES products(product_id)
    )
    """)

    cur.execute("CREATE INDEX IF NOT EXISTS idx_price_history_pid_time ON price_history(product_id, recorded_at)")
    con.commit()
    con.close()

def upsert_products(products: Iterable[Dict[str, Any]]) -> None:
    con = connect()
    cur = con.cursor()
    cur.executemany("""
        INSERT INTO products(product_id, name, url)
        VALUES(?, ?, ?)
        ON CONFLICT(product_id) DO UPDATE SET
            name=excluded.name,
            url=excluded.url
    """, [(p["product_id"], p["name"], p["url"]) for p in products])
    con.commit()
    con.close()

def insert_prices(prices: Iterable[Dict[str, Any]]) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    con = connect()
    cur = con.cursor()
    cur.executemany("""
        INSERT INTO price_history(product_id, price_lkr, recorded_at)
        VALUES(?, ?, ?)
    """, [(p["product_id"], float(p["price_lkr"]), now) for p in prices])
    con.commit()
    con.close()

def get_last_price(product_id: str) -> Optional[float]:
    con = connect()
    cur = con.cursor()
    cur.execute("""
        SELECT price_lkr
        FROM price_history
        WHERE product_id=?
        ORDER BY recorded_at DESC
        LIMIT 1
    """, (product_id,))
    row = cur.fetchone()
    con.close()
    return float(row[0]) if row else None
