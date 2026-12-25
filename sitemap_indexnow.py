#!/usr/bin/env python3
"""
Make AI Price Watch findable.

Why this exists: every asset in this funnel is rebuilt daily and none of it has ever had
organic discovery. The GitHub traffic API reported 0 views on the repo across four measured
days in October 2026, and a page nobody is told about and no crawler indexes is a page that
does not exist. Publishing was never the bottleneck; being found was.

So this writes, at the site root:
  sitemap.xml      every dated digest page + the main offer pages, lastmod from the log
  robots.txt       allow all, point at the sitemap
  <key>.txt        IndexNow key file (Bing/Yandex/Seznam), so a URL can be pushed on publish

and then submits today's URLs to IndexNow. Google ignores IndexNow, so this is not a
complete fix, but it is the one indexing route that needs no account, no card and no Sam.

Usage: python3 sitemap_indexnow.py            # write files, no submission
       python3 sitemap_indexnow.py --push     # write files, then POST today's URLs
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = "https://ai-price-watch-beta.vercel.app"
KEY = "8f3c1d9a7e2b46c5a0d4f6b81c9372e5"  # not a secret: it is a public ownership token
KEYFILE = f"{KEY}.txt"

# the pages a buyer can actually act on, in the order a stranger should meet them
CORE = [
    ("", "daily"),
    ("/digest/", "daily"),
    ("/week/", "weekly"),
    ("/clinic/", "weekly"),
    ("/voice/", "weekly"),
    ("/voice/resell/", "weekly"),
    ("/msp/resell/", "weekly"),
    ("/column/", "weekly"),
    ("/audit/", "weekly"),
    ("/benchmark/", "daily"),
    ("/finops/", "daily"),
    ("/selfhost/", "daily"),
    ("/agentmeter/", "daily"),
    ("/zdr/", "daily"),
    ("/claude-rates/", "daily"),
    ("/leaving-claude/", "daily"),
    ("/moved-to/", "daily"),
    ("/schema-bill/", "daily"),
    ("/lockout/", "daily"),
    ("/gguf/", "daily"),
    ("/cascade/", "daily"),
    ("/mix/", "daily"),
    ("/cost-index/", "daily"),
    ("/credits/", "daily"),
    ("/repricing/", "weekly"),
    ("/api-docs/", "weekly"),
    ("/models/", "daily"),
]


def model_pages():
    """One dated price-history page per model id (build_models.py). lastmod = latest log date."""
    d = os.path.join(ROOT, "model")
    if not os.path.isdir(d):
        return []
    lastmod = date.today().isoformat()
    try:
        ch = json.load(open(os.path.join(ROOT, "data", "changes.json")))
        lastmod = sorted({c["date"] for c in ch})[-1]
    except Exception:  # noqa: BLE001 - fall back to today, never hide the pages
        pass
    slugs = sorted(x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x)))
    return [(f"{BASE}/model/{s}/", lastmod, "0.6") for s in slugs]


def digests():
    d = os.path.join(ROOT, "digest")
    if not os.path.isdir(d):
        return []
    days = [x for x in os.listdir(d) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)]
    return sorted(days, reverse=True)


def write_sitemap():
    today = date.today().isoformat()
    urls = []
    for path, _freq in CORE:
        urls.append((BASE + path + ("/" if path and not path.endswith("/") else ""), today, "1.0" if path in ("", "/digest/") else "0.8"))
    for day in digests():
        urls.append((f"{BASE}/digest/{day}/", day, "0.9"))
    urls.extend(model_pages())
    wk = os.path.join(ROOT, "week")
    if os.path.isdir(wk):
        for x in sorted([y for y in os.listdir(wk) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", y)], reverse=True):
            urls.append((f"{BASE}/week/{x}/", x, "0.9"))
    body = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lastmod, prio in urls:
        body.append(f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod><priority>{prio}</priority></url>")
    body.append("</urlset>")
    open(os.path.join(ROOT, "sitemap.xml"), "w").write("\n".join(body) + "\n")
    return [u[0] for u in urls]


def write_robots():
    txt = (
        "User-agent: *\n"
        "Allow: /\n"
        "\n"
        f"Sitemap: {BASE}/sitemap.xml\n"
    )
    open(os.path.join(ROOT, "robots.txt"), "w").write(txt)


def write_key():
    open(os.path.join(ROOT, KEYFILE), "w").write(KEY + "\n")


def push(urls):
    payload = json.dumps({
        "host": BASE.split("//")[1],
        "key": KEY,
        "keyLocation": f"{BASE}/{KEYFILE}",
        "urlList": urls[:10000],
    }).encode()
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, r.read(400).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001 - report, never fake
        return "ERROR", repr(e)


if __name__ == "__main__":
    urls = write_sitemap()
    write_robots()
    write_key()
    print(f"wrote sitemap.xml ({len(urls)} urls), robots.txt, {KEYFILE}")
    if "--push" in sys.argv:
        todays = [u for u in urls if date.today().isoformat() in u or u.count("/") <= 4]
        status, body = push(urls)
        print(f"indexnow status={status} body={body[:200]}")
        with open(os.path.join(ROOT, "data", "indexnow.log"), "a") as f:
            f.write(f"{date.today().isoformat()} urls={len(urls)} status={status} {body[:120]}\n")
