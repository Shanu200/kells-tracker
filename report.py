from __future__ import annotations
from datetime import date
from pathlib import Path
import pandas as pd

from db import connect, init_db

def generate_daily_report() -> Path | None:
    init_db()
    con = connect()

    # Latest price per product
    df = pd.read_sql_query("""
    SELECT p.product_id, p.name, p.url, h.price_lkr, h.recorded_at
    FROM products p
    JOIN (
      SELECT product_id, MAX(recorded_at) AS max_time
      FROM price_history
      GROUP BY product_id
    ) x ON x.product_id = p.product_id
    JOIN price_history h ON h.product_id = x.product_id AND h.recorded_at = x.max_time
    """, con)

    if df.empty:
        return None

    # Price drop: compare latest vs previous
    drop = pd.read_sql_query("""
    WITH ranked AS (
      SELECT product_id, price_lkr, recorded_at,
             ROW_NUMBER() OVER (PARTITION BY product_id ORDER BY recorded_at DESC) AS rn
      FROM price_history
    )
    SELECT p.name, p.url,
           r1.price_lkr AS latest_price,
           r2.price_lkr AS previous_price,
           (r2.price_lkr - r1.price_lkr) AS drop_lkr,
           r1.recorded_at AS latest_time
    FROM ranked r1
    JOIN ranked r2 ON r1.product_id=r2.product_id AND r2.rn=2
    JOIN products p ON p.product_id=r1.product_id
    WHERE r1.rn=1
    ORDER BY drop_lkr DESC
    """, con)

    con.close()

    out_dir = Path("reports")
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"report_{date.today().isoformat()}.xlsx"

    cheapest = df.sort_values("price_lkr").head(50)

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        df.sort_values("name").to_excel(writer, index=False, sheet_name="Latest Prices")
        cheapest.to_excel(writer, index=False, sheet_name="Cheapest Top 50")
        if not drop.empty:
            drop.to_excel(writer, index=False, sheet_name="Price Drops")
    return out_path
