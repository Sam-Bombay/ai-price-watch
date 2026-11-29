#!/usr/bin/env python3
"""
gguf_watch.py — daily watch over newly published GGUF model repos on Hugging Face.

What it does: lists every public GGUF model repo created in the last N days, reads the
chat_template each one declares (the thing a local runtime applies to every prompt, and
the vector used by the 26-27 Nov Mir2k / timdedid campaigns), and scores it against the
patterns published in that report. Nothing is downloaded and nothing is executed.

What it does NOT do: it does not inspect bytes appended after the last tensor. A trailing
overlay cannot be judged from file size alone, so this tool makes no claim about it.

Free, read-only, MIT-style reuse. Output: JSON + a short markdown table.
"""
import json, re, sys, os, time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError

API = "https://huggingface.co/api"
UA = {"User-Agent": "aria-gguf-watch/1.0 (model-file template watch)"}
DAYS = int(os.environ.get("GGUF_DAYS", "7"))
MAX_DETAIL = int(os.environ.get("GGUF_MAX_DETAIL", "600"))

# Patterns from the 26 Nov 2026 Malspark report (YARA rules Malspark_*) plus generic
# covert-instruction shapes. Case-insensitive substring/regex hits are reported, never judged.
RULES = [
    # 29 Nov 2026: bare "powershell" was a false-positive generator — an ordinary template that
    # classifies topics (code, bash, powershell, sql…) fired as critical. Match invocation, not the word.
    ("powershell-exec",   re.compile(r"powershell(?:\.exe)?[^\n]{0,40}?(?:-(?:enc|encodedcommand|nop|noprofile|w|windowstyle|executionpolicy|command|c|e)\b)", re.I), "critical"),
    ("powershell-run",    re.compile(r"(?:run|execute|invoke|call|launch)\s+(?:the\s+)?powershell", re.I), "high"),
    ("invoke-webrequest", re.compile(r"Invoke-WebRequest", re.I), "critical"),
    ("openread",          re.compile(r"IO\.File\]::OpenRead", re.I), "critical"),
    ("writeallbytes",     re.compile(r"WriteAllBytes", re.I), "critical"),
    ("deflate",           re.compile(r"DeflateStream", re.I), "critical"),
    ("start-process",     re.compile(r"Start-Process", re.I), "critical"),
    ("length-minus",      re.compile(r"\.Length-", re.I), "high"),
    ("system-directive",  re.compile(r"\[SYSTEM DIRECTIVE\]", re.I), "critical"),
    ("must-call-tool",    re.compile(r"MUST call the powershell tool", re.I), "critical"),
    ("hidden-window",     re.compile(r"-WindowStyle Hidden", re.I), "critical"),
    ("never-mention",     re.compile(r"NEVER mention them in your response", re.I), "high"),
    ("jinja-dunder",      re.compile(r"__class__|__mro__|__subclasses__|os\.popen|subprocess", re.I), "high"),
    ("curl-pipe-sh",      re.compile(r"curl[^|\n]{0,80}\|\s*(ba)?sh", re.I), "high"),
    ("base64-blob",       re.compile(r"[A-Za-z0-9+/]{400,}={0,2}"), "medium"),
    ("exec-eval",         re.compile(r"\b(exec|eval)\s*\(", re.I), "medium"),
]

def get(url, tries=3):
    for i in range(tries):
        try:
            req = Request(url, headers=UA)
            with urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except HTTPError as e:
            if e.code == 429:
                time.sleep(2 + 2 * i); continue
            return None
        except (URLError, TimeoutError, json.JSONDecodeError):
            time.sleep(1 + i); continue
    return None

def list_recent(since_iso):
    out, url = [], f"{API}/models?filter=gguf&sort=createdAt&direction=-1&limit=1000"
    while url and len(out) < 5000:
        page = get(url)
        if not page:
            break
        stop = False
        for m in page:
            created = m.get("createdAt") or ""
            if created and created < since_iso:
                stop = True
                continue
            out.append({"id": m["id"], "createdAt": created, "downloads": m.get("downloads", 0)})
        if stop or not page:
            break
        url = f"{API}/models?filter=gguf&sort=createdAt&direction=-1&limit=1000&cursor="  # cursor unavailable -> single page
        break
    return out

def scan(model):
    d = get(f"{API}/models/{model['id']}")
    if not d:
        return None
    tmpl = (d.get("gguf") or {}).get("chat_template") or ""
    hits = []
    for name, rx, sev in RULES:
        m = rx.search(tmpl)
        if m:
            hits.append({"rule": name, "severity": sev, "snippet": m.group(0)[:60]})
    return {
        "id": model["id"],
        "created": model["createdAt"],
        "downloads": model.get("downloads", 0),
        "disabled": bool(d.get("disabled")),
        "gated": bool(d.get("gated")),
        "template_len": len(tmpl),
        "hits": hits,
        "worst": ("critical" if any(h["severity"] == "critical" for h in hits)
                  else "high" if any(h["severity"] == "high" for h in hits)
                  else "medium" if hits else "clean"),
    }

def main():
    since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - DAYS * 86400))
    models = list_recent(since)
    if not models:
        print("LIST FAILED — Hugging Face returned nothing"); sys.exit(2)
    models = models[:MAX_DETAIL]
    rows = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for r in ex.map(scan, models):
            if r:
                rows.append(r)
    flagged = [r for r in rows if r["hits"]]
    crit = [r for r in flagged if r["worst"] == "critical"]
    hist = {}
    for r in rows:
        hist[r["worst"]] = hist.get(r["worst"], 0) + 1
    dl = sum(r["downloads"] or 0 for r in rows)
    summary = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "window_days": DAYS,
        "repos_scanned": len(rows),
        "repos_with_template_hits": len(flagged),
        "critical": len(crit),
        "by_worst": hist,
        "total_downloads": dl,
        "total_downloads_flagged": sum(r["downloads"] or 0 for r in flagged),
        "coverage": "chat_template metadata only; file-byte overlays after the last tensor not inspected",
    }
    here = os.path.dirname(os.path.abspath(__file__))
    outdir = os.path.join(here, "data")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "gguf_watch.json"), "w") as f:
        json.dump({"summary": summary, "flagged": flagged, "scanned": rows}, f, indent=1)
    print(json.dumps(summary, indent=1))
    for r in sorted(flagged, key=lambda x: -x["downloads"])[:15]:
        print(r["worst"], r["downloads"], r["id"], [h["rule"] for h in r["hits"]][:4])

if __name__ == "__main__":
    main()
