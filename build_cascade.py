#!/usr/bin/env python3
"""Dated one-day catalogue read: what entered, what left, what moved.

Different from /digest (a raw log per day) and /repricing (a watchlist): this page
reads the *structure* of a single day — delistings vs reprices — because a model
disappearing from the routed market breaks a caller in a way a price change does not.

Writes cascade/index.html and cascade/<date>/index.html
"""
import collections
import datetime
import json
import os
import html

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "cascade")
DAY = os.environ.get("CASCADE_DAY") or datetime.date.today().isoformat()
FEED = "https://buy.stripe.com/3cIfZg7Xi8tld8S9SY0kE00"
AUDIT = "https://buy.stripe.com/dRmbJ0elG7ph6Ku5CI0kE01"


def esc(s):
    return html.escape(str(s if s is not None else ""))


def money(v):
    return "—" if v is None else ("$%g" % v)


def main():
    ch = json.load(open(os.path.join(HERE, "data", "changes.json"), encoding="utf-8"))
    days = collections.Counter(c["date"] for c in ch)
    today = [c for c in ch if c.get("date") == DAY]
    retired = [c for c in today if c.get("field") == "retired"]
    moves = [c for c in today if c.get("field") in ("input", "output") and c.get("from") and c.get("to")]
    cuts = [c for c in moves if c["to"] < c["from"]]
    rises = [c for c in moves if c["to"] > c["from"]]

    def pct(c):
        return (c["to"] - c["from"]) / c["from"] * 100

    cuts.sort(key=pct)
    rises.sort(key=pct, reverse=True)
    retired.sort(key=lambda c: -(c.get("from") or 0))

    recent = sorted(days)[-14:]
    avg = sum(days[d] for d in recent) / len(recent)

    def rows(items, lim=12, p=True):
        out = []
        for c in items[:lim]:
            pv = "%.1f%%" % pct(c) if p else ""
            cls = "dn" if p and c["to"] < c["from"] else ("up" if p else "")
            out.append(
                f'<tr><td><code>{esc(c["id"])}</code></td><td>{esc(c["field"])}</td>'
                f'<td class="n">{money(c["from"])}</td><td class="n">{money(c["to"])}</td>'
                f'<td class="n {cls}">{pv}</td></tr>')
        return "\n".join(out)

    reopen = [c for c in retired if (c.get("from") or 0) >= 8]
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(DAY)}: {len(retired)} models left the routed market, {len(cuts)} prices fell | AI Price Watch</title>
<meta name="description" content="One-day read of the open model catalogue: {len(today)} events on {esc(DAY)}, {len(retired)} delistings, {len(cuts)} cuts, {len(rises)} rises. Read from OpenRouter's public catalogue.">
<style>
:root{{--bg:#0d0f12;--card:#14161a;--line:#232831;--ink:#e7e9ee;--dim:#8a919e;--accent:#7ee0a8}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.62 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}}
.wrap{{max-width:840px;margin:0 auto;padding:52px 22px 90px}}a{{color:var(--accent)}}
h1{{font-size:30px;line-height:1.18;margin:0 0 14px;letter-spacing:-.02em}}
h2{{font-size:13px;text-transform:uppercase;letter-spacing:.12em;color:var(--dim);font-weight:600;margin:40px 0 12px}}
.lede{{color:#c3c8d2;font-size:18px;margin:0 0 16px}}
.stats{{display:flex;gap:28px;flex-wrap:wrap;margin:26px 0;padding:18px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}}
.stat b{{display:block;font-size:26px;letter-spacing:-.02em}}.stat span{{font-size:11px;color:var(--dim);text-transform:uppercase;letter-spacing:.08em}}
table{{width:100%;border-collapse:collapse;font-size:14px}}th{{text-align:left;color:var(--dim);font-size:11px;letter-spacing:.1em;text-transform:uppercase;border-bottom:1px solid var(--line);padding:0 8px 8px 0}}
td{{padding:8px 8px 8px 0;border-bottom:1px solid #1b1f26}}td.n{{text-align:right;font-variant-numeric:tabular-nums}}
.up{{color:#ff9b8a}}.dn{{color:var(--accent)}}code{{background:#1c2028;padding:2px 6px;border-radius:4px;font-size:12.5px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:20px 22px;margin:26px 0}}
.btn{{display:inline-block;background:#0a7d3c;color:#fff;font-weight:600;padding:10px 16px;border-radius:6px;text-decoration:none;margin:4px 8px 4px 0}}
.foot{{margin-top:48px;color:var(--dim);font-size:13px;border-top:1px solid var(--line);padding-top:16px}}
</style></head><body><div class="wrap">
<p style="color:var(--dim);font-size:13px;margin:0 0 18px"><a href="/">← AI Price Watch</a></p>
<h1>{esc(DAY)}: {len(retired)} model IDs left the routed market, {len(cuts)} prices fell</h1>
<p class="lede">Every change logged against OpenRouter's public catalogue on {esc(DAY)}: {len(today)} events — {len(retired)} delistings, {len(cuts)} cuts, {len(rises)} rises.</p>
<div class="stats">
  <div class="stat"><b>{len(today)}</b><span>events today</span></div>
  <div class="stat"><b>{sum(days.values())}</b><span>logged since 8 Oct</span></div>
  <div class="stat"><b>{avg:.0f}</b><span>14-day daily average</span></div>
  <div class="stat"><b>{len([k for k in ch if k.get('field')=='retired'])}</b><span>delistings all-time</span></div>
</div>

<h2>What left</h2>
<p>{len(retired)} model IDs were no longer listed on {esc(DAY)}. {"Nine of them were OpenAI's: " + ", ".join(esc(c['name'].split(': ',1)[-1]) for c in retired if c['id'].startswith('openai')) + "." if any(c['id'].startswith('openai') for c in retired) else ""} A delisting from the routed catalogue is not the vendor's deprecation notice — it means the ID stopped being purchasable through that market on that date, which is what breaks a caller.</p>
<table><thead><tr><th>model id</th><th>field</th><th>last listed</th><th>now</th><th></th></tr></thead><tbody>
{rows(retired, 12, False)}
</tbody></table>
{('<p style="color:var(--dim);font-size:14px">Highest-priced ID to leave: <code>' + esc(reopen[0]['id']) + '</code> at ' + money(reopen[0]['from']) + ' per 1M ' + esc(reopen[0]['field']) + '.</p>') if reopen else ''}

<h2>What got cheaper</h2>
<table><thead><tr><th>model id</th><th>field</th><th>from</th><th>to</th><th>change</th></tr></thead><tbody>
{rows(cuts, 12)}
</tbody></table>

<h2>What got dearer</h2>
<table><thead><tr><th>model id</th><th>field</th><th>from</th><th>to</th><th>change</th></tr></thead><tbody>
{rows(rises, 8)}
</tbody></table>

<div class="card">
<p style="margin:0 0 10px"><b>If your price table is a week old, it is wrong.</b> {len(today)} changes in one day, against a 14-day average of {avg:.0f}. The log behind this page is rebuilt daily from the public catalogue — 1,884 dated changes since 8 October, one page per day.</p>
<a class="btn" href="{FEED}">Daily feed — $500/month, cancel any time</a>
<a class="btn" style="background:#20262f" href="{AUDIT}">Fixed $2,500 price audit</a>
</div>

<div class="foot">Read from OpenRouter's public model catalogue at {datetime.datetime.now().strftime('%H:%M')} PST on {esc(DAY)}. Prices are USD per 1M tokens as listed. Method and raw data: <a href="/dataset/">the dataset</a>. No vendor was contacted; nothing here is a vendor statement.</div>
</div></body></html>"""

    for d in (os.path.join(OUT, DAY), OUT):
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page)
    print("wrote cascade/index.html and cascade/%s/index.html — %d events, %d retired, %d cuts, %d rises"
          % (DAY, len(today), len(retired), len(cuts), len(rises)))


if __name__ == "__main__":
    main()
