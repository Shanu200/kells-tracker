from __future__ import annotations
import re
import hashlib
from typing import List, Dict, Any
from playwright.sync_api import sync_playwright

def _to_price(text: str) -> float | None:
    # Extract like "Rs 1,290.00" or "1290"
    m = re.search(r"(\d[\d,]*\.?\d*)", text.replace(" ", ""))
    if not m:
        return None
    return float(m.group(1).replace(",", ""))

def _make_id(url: str, name: str) -> str:
    base = (url or "") + "||" + (name or "")
    return hashlib.sha1(base.encode("utf-8")).hexdigest()

def scrape_pages(seed_pages: List[str], headless: bool = True, max_items_per_page: int = 200) -> List[Dict[str, Any]]:
    """
    Returns list of items:
      { product_id, name, url, price_lkr }
    """
    results: List[Dict[str, Any]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        page = browser.new_page()

        for url in seed_pages:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(5000)  # wait 3s for JS to paint products


            # Generic product-card strategy:
            # We try a few common patterns.
            candidates = []

            # Strategy A: Any card-like blocks containing "Rs"
            blocks = page.locator("text=Rs").locator("..")
            count = min(blocks.count(), max_items_per_page)
            for i in range(count):
                candidates.append(blocks.nth(i))

            # If too noisy, fallback: look for anchors linking to product pages
            if len(candidates) < 10:
                anchors = page.locator("a[href*='/product']")
                count = min(anchors.count(), max_items_per_page)
                for i in range(count):
                    candidates.append(anchors.nth(i).locator(".."))

            seen = set()

            for c in candidates:
                try:
                    # Find name: prefer headings / strong text
                    name = ""
                    for sel in ["h3", "h2", "h4", "strong", "[class*='title']", "[class*='name']"]:
                        loc = c.locator(sel)
                        if loc.count() > 0:
                            name = loc.first.inner_text().strip()
                            if name:
                                break

                    # Find price text containing Rs
                    text = c.inner_text().replace("\n", " ")
                    if "Rs" not in text:
                        continue

                    # price may appear multiple times; take the smallest number near Rs (often discounted)
                    prices = []
                    for m in re.finditer(r"Rs\.?\s*([\d,]+(?:\.\d+)?)", text):
                        prices.append(float(m.group(1).replace(",", "")))
                    if not prices:
                        # fallback numeric
                        pnum = _to_price(text)
                        if pnum is not None:
                            prices = [pnum]
                    if not prices:
                        continue
                    price_lkr = min(prices)

                    # Find product link
                    link = ""
                    # any anchor in card
                    a = c.locator("a[href]").first
                    if a.count() > 0:
                        href = a.get_attribute("href") or ""
                        if href.startswith("http"):
                            link = href
                        elif href.startswith("/"):
                            link = "https://www.keellssuper.com" + href

                    if not name:
                        # last resort: short text before Rs
                        parts = text.split("Rs")[0].strip()
                        name = parts[:80].strip() if parts else "Unknown item"

                    product_id = _make_id(link, name)
                    if product_id in seen:
                        continue
                    seen.add(product_id)

                    results.append({
                        "product_id": product_id,
                        "name": name,
                        "url": link if link else url,
                        "price_lkr": float(price_lkr),
                        "source_page": url
                    })
                except Exception:
                    continue

        browser.close()

    # Remove obvious junk/duplicates
    cleaned = []
    for r in results:
        if r["price_lkr"] <= 0:
            continue
        cleaned.append(r)
    return cleaned
