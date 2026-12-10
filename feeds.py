#!/usr/bin/env python3
"""Fetch public RSS/Atom feeds, keep conflict-related headlines, write news.json.
Standard library only. Edit FEEDS and TOPICS below to tune what is tracked."""
import gzip, html, json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

FEEDS = {
    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    "BBC World": "http://feeds.bbci.co.uk/news/world/rss.xml",
    "UN News": "https://news.un.org/feed/subscribe/en/news/all/rss.xml",
    "DW": "https://rss.dw.com/rdf/rss-en-world",
    "The Guardian": "https://www.theguardian.com/world/rss",
}
if os.environ.get("FEEDS_OVERRIDE"):  # used for local testing
    FEEDS = json.loads(os.environ["FEEDS_OVERRIDE"])

# conflict id (must match ids in index.html) -> regex matched against title + summary
TOPICS = {
    "ukr": r"ukrain|kyiv|kiev\b|zelensk|donetsk|zaporizh|kharkiv|crimea",
    "irn": r"\biran|hormuz|tehran|irgc|revolutionary guard",
    "gaza": r"\bgaza|hamas|rafah|khan younis",
    "lbn": r"lebanon|hezbollah|beirut",
    "sdn": r"(?<!south )\bsudan|sudanese|\brsf\b|darfur|kordofan|fasher|khartoum",
    "ssd": r"south sudan",
    "mmr": r"myanmar|burma|rakhine|arakan|\bnug\b",
    "drc": r"\bcongo|\bm23\b|\bgoma\b|\bkivu|bukavu",
    "yem": r"yemen|houthi|sanaa",
    "sah": r"\bmali\b|burkina|\bniger\b|sahel|jnim|bamako|ouagadougou",
    "mex": r"sinaloa|\bcjng\b|jalisco|mexic\w+ cartel|cartel.{0,40}mexic",
    "hti": r"haiti|port-au-prince",
    "pak": r"pakistan.{0,80}(afghan|taliban)|(afghan|taliban).{0,80}pakistan|nimr?oz|reko diq|durand line|\bttp\b|balochistan",
    "som": r"somali|al-shabaab|mogadishu",
    "nga": r"nigeria|boko haram|iswap",
    "col": r"colombia|\beln\b|\bfarc\b",
}
TOPICS = {k: re.compile(v, re.I) for k, v in TOPICS.items()}
ACTION = re.compile(r"\b(strikes?|airstrikes?|attacks?|killed|kills?|dead|deaths?|ceasefire|truce|offensive|troops|war|missiles?|drones?|shelling|clashes|fighting|bombing|bombed|talks|sanctions|blockade|hostages?|siege|militants|insurgents|rebels|casualties|displaced)\b", re.I)
KEEP_DAYS, MAX_ITEMS = 7, 200
UA = {"User-Agent": "conflict-dashboard/1.0 (+RSS reader)"}

BROWSER = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/xml, application/json;q=0.9, */*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "identity",
}

def fetch(url):
    """Download a URL like a browser would; unpack gzip and strip any BOM/whitespace."""
    data = urllib.request.urlopen(urllib.request.Request(url, headers=BROWSER), timeout=25).read()
    if data[:2] == b"\x1f\x8b": data = gzip.decompress(data)
    return data.lstrip(b"\xef\xbb\xbf \r\n\t")

def strip(tag): return tag.split("}")[-1]

def parse_date(s):
    if not s: return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try: d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception: return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

def entries(xml_bytes):
    root = ET.fromstring(xml_bytes)
    for el in root.iter():
        if strip(el.tag) not in ("item", "entry"): continue
        f = {}
        for ch in el:
            k = strip(ch.tag)
            if k == "link":
                f["link"] = ch.get("href") or (ch.text or "").strip()
            elif k in ("title", "description", "summary", "pubDate", "published", "updated", "date"):
                f.setdefault(k, (ch.text or "").strip())
        yield f

def clean(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def main():
    now = datetime.now(timezone.utc); cutoff = now - timedelta(days=KEEP_DAYS)
    old = {}
    try:
        for it in json.load(open("news.json")).get("items", []): old[it["u"]] = it
    except Exception: pass
    found = dict(old)
    for src, url in FEEDS.items():
        try:
            data = fetch(url)
            n = 0
            for e in entries(data):
                title = clean(e.get("title")); link = e.get("link", "")
                if not title or not link.startswith("https://") and not link.startswith("http://"): continue
                text = title + " " + clean(e.get("description") or e.get("summary"))
                ids = [k for k, rx in TOPICS.items() if rx.search(text)]
                if not ids or not ACTION.search(text): continue
                d = parse_date(e.get("pubDate") or e.get("published") or e.get("updated") or e.get("date")) or now
                if d < cutoff: continue
                found[link] = {"t": d.isoformat(), "s": src, "h": title, "u": link, "c": ids}; n += 1
            print(f"{src}: {n} matching items")
        except Exception as ex:
            print(f"{src}: FAILED ({ex})", file=sys.stderr)
    seen, items = set(), []
    for it in sorted(found.values(), key=lambda x: x["t"], reverse=True):
        key = re.sub(r"\W+", "", it["h"].lower())[:80]
        if key in seen or it["t"] < cutoff.isoformat(): continue
        seen.add(key); items.append(it)
    json.dump({"updated": now.isoformat(), "items": items[:MAX_ITEMS]}, open("news.json", "w"), ensure_ascii=False, indent=1)
    print(f"wrote {min(len(items), MAX_ITEMS)} items")
    fetch_posts(now)

def fetch_posts(now):
    """Read your Substack (RSS, then API, then a relay) and write posts.json."""
    try: cfg = json.load(open("config.json"))
    except Exception: cfg = {}
    base = (cfg.get("substack") or "").rstrip("/")
    override = os.environ.get("SUBSTACK_FEED")
    if not override and not base.startswith("https://"):
        print("Substack: not configured (set it in config.json)"); return
    posts, errs = [], []
    def add(title, link, date, desc):
        if not title or not link: return
        d = parse_date(date) or now
        desc = clean(desc)
        ids = [k for k, rx in TOPICS.items() if rx.search(title + " " + desc)]
        posts.append({"t": d.isoformat(), "h": clean(title), "u": link, "d": desc[:220], "c": ids})
    if override: attempts = [("rss", override)]
    else: attempts = [("rss", base + "/feed"),
                      ("api", base + "/api/v1/archive?sort=new&limit=15"),
                      ("relay", "https://api.rss2json.com/v1/api.json?rss_url=" + urllib.parse.quote(base + "/feed", safe=""))]
    for kind, url in attempts:
        try:
            data = fetch(url)
            if kind == "rss":
                for e in entries(data): add(e.get("title"), e.get("link", ""), e.get("pubDate") or e.get("published") or e.get("updated"), e.get("description") or e.get("summary"))
            elif kind == "api":
                for p in json.loads(data): add(p.get("title"), p.get("canonical_url"), p.get("post_date"), p.get("subtitle") or p.get("description"))
            else:
                for p in json.loads(data).get("items", []): add(p.get("title"), p.get("link"), p.get("pubDate"), p.get("description"))
            if posts:
                print(f"Substack: {len(posts)} posts via {kind}"); break
            errs.append(f"{kind}: no posts found")
        except Exception as ex:
            errs.append(f"{kind}: {ex}")
    if not posts:
        print("Substack: FAILED (" + "; ".join(errs) + ")", file=sys.stderr); return
    posts.sort(key=lambda x: x["t"], reverse=True)
    json.dump({"updated": now.isoformat(), "items": posts[:30]}, open("posts.json", "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__": main()
