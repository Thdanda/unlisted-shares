"""Per-share key figures (data/details.json) and daily price history (data/history.json)."""
import json, time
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

def parse(html, name=""):
    s = list(BeautifulSoup(html, "html.parser").stripped_strings)
    out = {}
    if "About the company" in s:
        i = s.index("About the company")
        j = next((k for k in range(i + 1, len(s)) if s[k].startswith("Key data")), i + 1)
        parts = s[i + 1:j]
        if parts and (parts[0].lower() == name.lower() or (len(parts[0]) < 80 and not parts[0].endswith("."))):
            parts = parts[1:]
        if parts:
            out["about"] = "\n".join(parts)[:3000]
    for i, t in enumerate(s[:-1]):
        if t in LABELS and t not in out:
            out[t] = s[i + 1]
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
