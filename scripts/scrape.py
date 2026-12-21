#!/usr/bin/env python3
"""Collect every share listed on https://unlistedzone.com/shares into data/shares.json.

Works by walking ?page=1, 2, 3 ... until a page adds nothing new.
Each share card is found through its "Details" link (/shares/<slug>), then the
name, sector, indicative price and availability are read from the same card.
"""
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = "https://unlistedzone.com"
LIST_URL = BASE + "/shares"
OUT = Path(__file__).resolve().parent.parent / "data" / "shares.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; UnlistedSharesSite/1.0; personal-info-page)"}
MAX_PAGES = 60
PRICE_RE = re.compile(r"₹\s*([\d,]+(?:\.\d+)?)")
SLUG_RE = re.compile(r"^/shares/[^/?#]+$")


def parse_price(text):
    m = PRICE_RE.search(text)
    return float(m.group(1).replace(",", "")) if m else None


def find_card(anchor):
    """Climb from the Details link to the smallest ancestor that holds one card only."""
    node = anchor
    while node.parent is not None:
        parent = node.parent
        links = {
            a["href"]
            for a in parent.find_all("a", href=True)
            if SLUG_RE.match(a["href"].replace(BASE, ""))
        }
        if len(links) > 1:
            return node
        node = parent
    return node


NOISE_RE = re.compile(r"^(indicative|enquire(?: to buy)?|not available|notify me|details(?:\s*[→>›»])?)$", re.I)
INITIALS_RE = re.compile(r"^[A-Z0-9]{1,3}$")


def parse_card(card, href):
    """Structure-independent: drop price/labels/initials, first line left = name, next = sector."""
    lines = [s.strip() for s in card.stripped_strings if s.strip()]
    text = " ".join(lines)
    price = parse_price(text)
    keep = []
    for s in lines:
        s2 = PRICE_RE.sub("", s).strip()
        if not s2 or NOISE_RE.match(s2) or INITIALS_RE.match(s2):
            continue
        keep.append(s2)
    img = card.find("img")
    logo = urljoin(BASE, img["src"]) if img and img.get("src") else None
    slug = href.rstrip("/").split("/")[-1]
    name = keep[0] if keep else ""
    if not name and img is not None:
        name = re.sub(r"\s+logo$", "", img.get("alt", ""))
    if not name:
        name = slug.replace("-", " ").title()  # last resort: never drop a share
    low = text.lower()
    status = "Not available" if ("not available" in low or "notify me" in low) else ("Available" if ("enquire" in low) else "Unknown")
    return {
        "slug": slug,
        "name": name,
        "sector": keep[1] if len(keep) > 1 else "",
        "price": price,
        "status": status,
        "logo": logo,
        "url": urljoin(BASE, href),
    }


def parse_card_old(card, href):
    lines = [s.strip() for s in card.stripped_strings if s.strip()]
    price_idx = next((i for i, s in enumerate(lines) if PRICE_RE.search(s)), None)
    price = parse_price(lines[price_idx]) if price_idx is not None else None

    img = card.find("img")
    logo = urljoin(BASE, img["src"]) if img and img.get("src") else None
    img_alt = img.get("alt", "") if img else ""

    # Name and sector are the two text lines just before the price.
    # Cards without a logo start with 2-letter initials, which we skip.
    name = sector = ""
    if price_idx is not None:
        before = lines[:price_idx]
        if len(before) >= 2:
            sector, name = before[-1], before[-2]
        elif before:
            name = before[-1]
    if not name and img_alt:
        name = re.sub(r"\s+logo$", "", img_alt)

    text = " ".join(lines).lower()
    if "not available" in text:
        status = "Not available"
    elif "enquire" in text:
        status = "Available"
    else:
        status = "Unknown"

    slug = href.rstrip("/").split("/")[-1]
    return {
        "slug": slug,
        "name": name,
        "sector": sector,
        "price": price,
        "status": status,
        "logo": logo,
        "url": urljoin(BASE, href),
    }


def parse_page(html):
    soup = BeautifulSoup(html, "html.parser")
    out = {}
    links = 0
    for a in soup.find_all("a", href=True):
        href = a["href"].replace(BASE, "")
        if not SLUG_RE.match(href):
            continue
        card = find_card(a)
        ctext = card.get_text(" ", strip=True).lower()
        if not ("details" in a.get_text(" ", strip=True).lower()
                or "enquire" in ctext or "notify me" in ctext):
            continue
        links += 1
        item = parse_card(card, href)
        out.setdefault(item["slug"], item)  # first occurrence (main list) wins
    if links != len(out):
        print(f"  note: {links} share links but {len(out)} unique shares on this page")
    return list(out.values())


def fetch(url):
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            if r.status_code == 200:
                return r.text
            print(f"  HTTP {r.status_code} for {url}", file=sys.stderr)
        except requests.RequestException as e:
            print(f"  error {e} for {url}", file=sys.stderr)
        time.sleep(2 * (attempt + 1))
    return None


def main():
    shares = {}
    for page in range(1, MAX_PAGES + 1):
        html = fetch(f"{LIST_URL}?page={page}")
        if html is None:
            print(f"Stopping: could not load page {page}", file=sys.stderr)
            break
        items = parse_page(html)
        new = [i for i in items if i["slug"] not in shares]
        print(f"page {page}: {len(items)} cards, {len(new)} new")
        if not new:
            break
        for i in new:
            shares[i["slug"]] = i
        time.sleep(1.5)  # be polite to the source site

    if not shares:
        sys.exit("No shares found; keeping the existing data file untouched.")

    # Safety: do not overwrite good data with a suspiciously small scrape.
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text())["count"]
            if len(shares) < old * 0.5:
                sys.exit(f"Only {len(shares)} shares vs {old} before; refusing to overwrite.")
        except (KeyError, ValueError):
            pass

    data = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": LIST_URL,
        "count": len(shares),
        "shares": sorted(shares.values(), key=lambda s: s["name"].lower()),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print(f"Saved {len(shares)} shares to {OUT}")


if __name__ == "__main__":
    main()
