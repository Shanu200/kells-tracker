from __future__ import annotations
import json
from pathlib import Path

from db import init_db, upsert_products, insert_prices
from keells_scraper import scrape_pages

def main():
    cfg = json.loads(Path("config.json").read_text(encoding="utf-8"))
    seed_pages = cfg["seed_pages"]
    headless = bool(cfg.get("headless", True))
    max_items = int(cfg.get("max_items_per_page", 200))

    init_db()

    items = scrape_pages(seed_pages, headless=headless, max_items_per_page=max_items)

    products = [{"product_id": i["product_id"], "name": i["name"], "url": i["url"]} for i in items]
    prices = [{"product_id": i["product_id"], "price_lkr": i["price_lkr"]} for i in items]

    upsert_products(products)
    insert_prices(prices)

    print(f"Saved: {len(items)} items.")

if __name__ == "__main__":
    main()
  