"""Per-share About text, key figures and financial tables (data/details.json) plus daily price history (data/history.json)."""
import json, re, time
from pathlib import Path
from bs4 import BeautifulSoup
from scrape import fetch

DATA = Path(__file__).resolve().parent.parent / "data"
LABELS = ["ISIN", "Lot size", "52-wk high", "52-wk low", "Market cap", "No. of shares",
          "P/E ratio", "P/B ratio", "Debt / Equity", "ROE", "Book value", "Face value"]

def load(name):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def save(name, obj):
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

def cell(td):
    t = td.get_text(" ", strip=True)
    m = re.match(r"^(.*?)\s*([▲▼]\s*\S+)$", t)
    return [m.group(1), m.group(2).replace(" ", "")] if m else [t, ""]

def kind(labels):
    j = " | ".join(labels).lower()
    if re.search(r"total assets|liabilit|net worth|borrowing|reserves|equity capital|share capital", j): return "Balance sheet"
    if re.search(r"operating|investing|financing|cash", j): return "Cash flow"
    return "Income"

def tables(soup):
    out = []
    for tb in soup.find_all("table"):
        trs = tb.find_all("tr")
        if len(trs) < 2: continue
        head = [c.get_text(" ", strip=True) for c in trs[0].find_all(["th", "td"])]
        if not head or head[0].lower() != "particulars": continue
        cols = [re.sub(r"\s*Latest$", "", c) for c in head[1:]]
        rows = []
        for tr in trs[1:]:
            tds = tr.find_all(["td", "th"])
            if len(tds) >= 2:
                rows.append([tds[0].get_text(" ", strip=True)] + [cell(td) for td in tds[1:]])
        if rows:
            out.append({"per": "Annual" if all(re.match(r"FY", c, re.I) for c in cols) else "Quarterly",
                        "st": kind([r[0] for r in rows]), "cols": cols, "rows": rows})
    return out

def parse(html, name=""):
    soup = BeautifulSoup(html, "html.parser")
    s = list(soup.stripped_strings)
    out = {}
    head = soup.find(lambda e: e.name in ("h2", "h3") and e.get_text().strip().startswith("About the company"))
    paras = []
    if head:
        for e in head.find_all_next(["p", "h2", "h3"]):
            if e.name != "p":
                if e.get_text().strip().startswith("Key data"): break
                continue
            txt = re.sub(r"\s+", " ", e.get_text()).strip()
            if txt: paras.append(txt)
    if paras:
        out["about"] = "\n".join(paras)[:8000]
    elif "About the company" in s:
        i = s.index("About the company")
        j = next((k for k in range(i + 1, len(s)) if s[k].startswith("Key data")), i + 1)
        parts = s[i + 1:j]
        if parts and (parts[0].lower() == name.lower() or (len(parts[0]) < 80 and not parts[0].endswith("."))):
            parts = parts[1:]
        if parts:
            out["about"] = "\n".join(parts)[:8000]
    for i, t in enumerate(s[:-1]):
        if t in LABELS and t not in out:
            # the rupee sign can sit in its own tag, so join it with the number after it
            out[t] = "".join(s[i + 1:i + 3]) if s[i + 1] == "₹" else s[i + 1]
    fin = tables(soup)
    if fin:
        out["fin"] = fin
    return out

def main():
    data = load("shares.json")
    old, hist, details = load("details.json"), load("history.json"), {}
    day = data["updated"][:10]
    for n, s in enumerate(data["shares"], 1):
        html = fetch(s["url"])
        details[s["slug"]] = (parse(html, s["name"]) if html else {}) or old.get(s["slug"], {})
        if s["price"]:
            h = [x for x in hist.get(s["slug"], []) if x[0] != day]
            hist[s["slug"]] = h + [[day, s["price"]]]
        print(n, s["slug"], len(details[s["slug"]]))
        time.sleep(1)
    save("details.json", details)
    save("history.json", hist)

if __name__ == "__main__":
    main()
