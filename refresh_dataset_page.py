#!/usr/bin/env python3
"""Keep dataset/index.html honest.

The page with the only self-serve $500/month buy button went a month stale
("Today, 13 November", 1,099 changes while the log held 1,884). A stale number on
the page that asks for money is a credibility bug, so the stats block, the sample
rows and the why-pay paragraph are now regenerated from data/changes.json.

Run daily after fetch_prices.py.
"""
import collections
import datetime
import html
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, "dataset", "index.html")


def esc(s):
    return html.escape(str(s))


def money(v):
    return "—" if v is None else ("$%g" % v)


def main():
    ch = json.load(open(os.path.join(HERE, "data", "changes.json"), encoding="utf-8"))
    latest = json.load(open(os.path.join(HERE, "data", "latest.json"), encoding="utf-8"))
    models = latest if isinstance(latest, list) else latest.get("models", [])
    today_date = max(c["date"] for c in ch)
    today = [c for c in ch if c["date"] == today_date]
    moves = [c for c in today if c.get("field") in ("input", "output") and c.get("from") and c.get("to")]
    moves.sort(key=lambda c: abs((c["to"] - c["from"]) / c["from"]), reverse=True)
    retired = [c for c in today if c.get("field") == "retired"]

    # trailing 14 days
    days = collections.Counter(c["date"] for c in ch)
    recent = sorted(days)[-14:]
    cutoff = recent[0]
    fort = [c for c in ch if c["date"] >= cutoff]
    fort_moves = [c for c in fort if c.get("field") in ("input", "output") and c.get("from") and c.get("to")]
    cuts = sum(1 for c in fort_moves if c["to"] < c["from"])
    rises = sum(1 for c in fort_moves if c["to"] > c["from"])
    avg = len(fort) / len(recent)

    stats = (
        '<div class="stats">\n'
        '  <div class="stat"><b>%s</b><span>logged changes</span></div>\n'
        '  <div class="stat"><b>%s</b><span>models tracked</span></div>\n'
        '  <div class="stat"><b>%s</b><span>changes today</span></div>\n'
        '  <div class="stat"><b>%s</b><span>delistings logged</span></div>\n'
        '</div>' % (f"{len(ch):,}", len(models), len(today),
                    sum(1 for c in ch if c.get("field") == "retired"))
    )

    rows = ['<tr><th>Model</th><th>Field</th><th class="n">From</th><th class="n">To</th><th class="n">Change</th></tr>']
    for c in moves[:6]:
        p = (c["to"] - c["from"]) / c["from"] * 100
        cls = "dn" if p < 0 else "up"
        rows.append('<tr><td>%s</td><td>%s</td><td class="n">%s</td><td class="n">%s</td>'
                    '<td class="n %s">%+.1f%%</td></tr>'
                    % (esc(c["name"]), esc(c["field"]), money(c["from"]), money(c["to"]), cls, p))
    for c in retired[:2]:
        rows.append('<tr><td>%s</td><td>delisted</td><td class="n">%s</td><td class="n">—</td>'
                    '<td class="n">retired</td></tr>' % (esc(c["name"]), money(c.get("from"))))
    table = '<table>\n' + "\n".join(rows) + "\n</table>"

    big = moves[0]
    bp = (big["to"] - big["from"]) / big["from"] * 100
    why = (
        '<p>Why it is worth paying for: on %s alone, %d changes, %d of them cuts and %d rises, '
        'plus %d model IDs delisted from the routed market. The largest single move was <code>%s</code> '
        '%s %s to %s (%+.1f%%). A price table assembled by hand is wrong within days; a table '
        'scraped weekly is wrong in both directions at once.</p>\n'
        '<p>Trailing 14 days: %d dated events, %d cuts against %d rises, %d delistings — an average of '
        '%.0f events a day. %s</p>'
        % (today_date, len(today),
           sum(1 for c in today if c.get("field") in ("input", "output") and c.get("to") and c.get("from") and c["to"] < c["from"]),
           sum(1 for c in today if c.get("field") in ("input", "output") and c.get("to") and c.get("from") and c["to"] > c["from"]),
           len(retired), esc(big["id"]), esc(big["field"]), money(big["from"]), money(big["to"]), bp,
           len(fort), cuts, rises, sum(1 for c in fort if c.get("field") == "retired"), avg,
           (('Nine OpenAI IDs — %s — left in one day; a delisting is not a vendor deprecation notice, '
             'it means the ID stopped being purchasable through the routed market on that date.'
             % ", ".join(esc(c["name"].split(": ", 1)[-1]) for c in retired if c["id"].startswith("openai")))
            if any(c["id"].startswith("openai") for c in retired) else "")
           )
    )

    s = open(PAGE, encoding="utf-8").read()
    s = re.sub(r'<div class="stats">.*?</div>\n(?=\n<h2)', stats + "\n", s, count=1, flags=re.S)
    s = re.sub(r'<h2>Today\'s log, first rows</h2>\n<table>.*?</table>',
               "<h2>%s log, largest moves</h2>\n%s" % (today_date, table), s, count=1, flags=re.S)
    s = re.sub(r'(<p>Why it is worth paying for:).*?(?=<p style="margin-bottom:0"><a href="https://buy\.stripe\.com)',
               why + "\n  ", s, count=1, flags=re.S)
    s = re.sub(r'<p class="lede">Every price change.*?</p>',
               '<p class="lede">Every price change across the open model market, logged with the date it '
               'happened. %d models, updated daily from the OpenRouter catalogue. This is the raw material '
               'behind <a href="../cost-index/">the AI Cost Index</a> and every brief on the front page.</p>'
               % len(models), s, count=1, flags=re.S)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("dataset page refreshed for %s: %d changes, %d models, %d today" % (today_date, len(ch), len(models), len(today)))


if __name__ == "__main__":
    main()
