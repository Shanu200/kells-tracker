from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
import streamlit as st

from db import connect, init_db
from report import generate_daily_report

st.set_page_config(page_title="Keells Price Tracker", layout="wide")
st.title("🛒 Keells Price Tracker")


cfg = json.loads(Path("config.json").read_text(encoding="utf-8"))
ALERT_DROP = float(cfg.get("alert_drop_lkr", 20))

init_db()
con = connect()

products = pd.read_sql_query("SELECT product_id, name, url FROM products ORDER BY name", con)

st.sidebar.header("Actions")
if st.sidebar.button("📥 Run scraper now (terminal)", help="Run: python scraper_run.py"):
    st.sidebar.info("Open terminal and run: python scraper_run.py")

if st.sidebar.button("📊 Generate Excel report now"):
    p = generate_daily_report()
    if p:
        st.sidebar.success(f"Saved: {p.as_posix()}")
    else:
        st.sidebar.warning("No data yet. Run scraper first.")

st.sidebar.divider()
st.sidebar.write(f"Price-drop alert threshold: Rs {ALERT_DROP:.0f}")

if products.empty:
    st.warning("No products in database yet. Run the scraper first:\n\n`python scraper_run.py`")
    st.stop()

# Search + dropdown
search = st.text_input("Search items")
filtered = products
if search.strip():
    filtered = products[products["name"].str.contains(search, case=False, na=False)]
    
if filtered.empty:
    st.warning("No items match your search. Clear the search box or run the scraper to add products.")
    st.stop()    

pick = st.selectbox("Select item", filtered["name"].tolist())
pid = filtered[filtered["name(id)"] == pick].iloc[0]["product_id"]

# History for selected product
hist = pd.read_sql_query("""
SELECT h.price_lkr, h.recorded_at, p.url
FROM price_history h
JOIN products p ON p.product_id = h.product_id
WHERE h.product_id=?
ORDER BY h.recorded_at DESC
LIMIT 50
""", con, params=(pid,))

latest_price = float(hist.iloc[0]["price_lkr"]) if not hist.empty else None
prev_price = float(hist.iloc[1]["price_lkr"]) if len(hist) > 1 else None

col1, col2, col3 = st.columns(3)
with col1:
    st.metric("Latest Price (LKR)", f"{latest_price:.2f}" if latest_price is not None else "-")
with col2:
    if prev_price is not None and latest_price is not None:
        st.metric("Change vs Previous", f"{(latest_price - prev_price):.2f}")
    else:
        st.metric("Change vs Previous", "-")
with col3:
    st.write("Product page:")
    st.write(hist.iloc[0]["url"] if not hist.empty else "")

# Alerts
if prev_price is not None and latest_price is not None:
    drop = prev_price - latest_price
    if drop >= ALERT_DROP:
        st.error(f"🚨 PRICE DROP ALERT: Dropped by Rs {drop:.2f} (threshold Rs {ALERT_DROP:.0f})")

st.subheader("History (latest 50 saves)")
st.dataframe(hist, use_container_width=True)

# Cheapest items right now 
st.subheader("Cheapest items right now")
latest = pd.read_sql_query("""
SELECT p.name, p.url, h.price_lkr, h.recorded_at
FROM products p
JOIN (
  SELECT product_id, MAX(recorded_at) AS max_time
  FROM price_history
  GROUP BY product_id
) x ON x.product_id = p.product_id
JOIN price_history h ON h.product_id = x.product_id AND h.recorded_at = x.max_time
ORDER BY h.price_lkr ASC
LIMIT 50
""", con)

st.dataframe(latest, use_container_width=True)
con.close()
