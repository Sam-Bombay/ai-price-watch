#!/usr/bin/env python3
"""Build /digest — a permanent dated page for every day the price log covers.

Why: the log already exists as data/changes.json, but a buyer (or a journalist, or an agent
crawling for "what changed in model pricing on a date") has no stable, human-readable, citable
URL per day. Each page carries only logged facts from data/changes.json:
  - every price move that day, named, with was/now and the percentage
  - additions and retirements
  - a count of models in the catalogue that day

No estimates. If nothing moved, the page says nothing moved. Free, static, no API key.
"""
import json, os, html, datetime, collections

ROOT = os.path.dirname(os.path.abspath(__file__))
CH = json.load(open(os.path.join(ROOT, 'data/changes.json')))
LATEST = json.load(open(os.path.join(ROOT, 'data/latest.json')))
BUILT = datetime.datetime.now().strftime('%Y-%m-%d %H:%M %Z')
MODELS = len(LATEST.get('models') or []) or LATEST.get('models_count') or 0

by_day = collections.OrderedDict()
for c in CH:
    by_day.setdefault(c['date'], []).append(c)
days = sorted(by_day, reverse=True)

CSS = """
  :root { --bg:#0b0c0e; --panel:#14161a; --line:#23272e; --txt:#e8eaed; --dim:#8b929c;
          --down:#4ade80; --up:#f87171; --accent:#7dd3fc; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--txt);
         font:16px/1.6 ui-sans-serif,-apple-system,"Segoe UI",Inter,Helvetica,Arial,sans-serif; }
  .wrap { max-width:820px; margin:0 auto; padding:64px 22px 90px; }
  h1 { font-size:33px; letter-spacing:-.02em; margin:0 0 10px; }
  h2 { font-size:14px; text-transform:uppercase; letter-spacing:.09em; color:var(--dim);
       margin:40px 0 12px; font-weight:600; }
  .sub { color:var(--dim); font-size:18px; margin:0 0 30px; }
  .hero { background:linear-gradient(180deg,#14161a,#101216); border:1px solid var(--line);
          border-left:3px solid var(--accent); border-radius:14px; padding:22px 24px; }
  .grid { display:grid; grid-template-columns:1fr 1fr 1fr 1fr; gap:12px; margin-top:16px; }
  .card { background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:16px 18px; }
  .big { font-size:26px; font-weight:700; letter-spacing:-.02em; display:block; }
  .card span.lbl { color:var(--dim); font-size:12.5px; }
  table { width:100%; border-collapse:collapse; font-size:14.5px; margin-top:8px; }
  th { text-align:left; color:var(--dim); font-weight:600; font-size:12px; text-transform:uppercase;
       letter-spacing:.07em; border-bottom:1px solid var(--line); padding:8px 6px; }
  td { padding:9px 6px; border-bottom:1px solid #1a1d22; }
  td.dimc { color:var(--dim); }
  .down { color:var(--down); font-weight:600; }
  .up { color:var(--up); font-weight:600; }
  .flat { color:var(--dim); }
  .note { color:var(--dim); font-size:13.5px; margin-top:10px; }
  .foot { margin-top:52px; padding-top:20px; border-top:1px solid var(--line); color:var(--dim); font-size:13.5px; }
  a { color:var(--accent); }
  ul.days { list-style:none; padding:0; margin:0; }
  ul.days li { display:flex; justify-content:space-between; gap:14px; padding:11px 2px;
               border-bottom:1px solid #1a1d22; font-size:15px; }
  @media (max-width:680px){ .grid{grid-template-columns:1fr 1fr;} h1{font-size:26px;} }
"""

FOOT = """  <div class="foot">
    <p>AI Price Watch · <a href="/">live tracker</a> · <a href="/digest/">all daily digests</a> ·
    <a href="/focus/">FOCUS 1.5 SKU Price export</a> ·
    <a href="/receipts">my own audit, line by line</a> · <a href="/feed.xml">feed</a></p>
    <p>Source: OpenRouter's public model catalogue, snapshotted daily. USD per million tokens.
    Generated %s. Nothing on this page is estimated; every line is a logged value.</p>
  </div>
</div>
</body>
</html>
""" % BUILT

HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<link rel="alternate" type="application/rss+xml" title="AI Price Watch — daily price briefs" href="/feed.xml">
<style>%s</style>
</head>
<body>
<div class="wrap">
"""


def money(v):
    return '—' if v is None else '$%.4f' % v


def row(c):
    pct = c.get('pct')
    if c['field'] in ('added',):
        return ('<tr><td>%s</td><td class="dimc">new listing</td><td class="dimc">—</td>'
                '<td>%s</td><td class="flat">added</td></tr>'
                % (html.escape(c['name']), money(c.get('to'))))
    if c['field'] == 'retired':
        return ('<tr><td>%s</td><td class="dimc">retired</td><td class="dimc">%s</td>'
                '<td>—</td><td class="flat">removed</td></tr>'
                % (html.escape(c['name']), money(c.get('from'))))
    if pct is None or c.get('from') is None or c.get('to') is None:
        return ('<tr><td>%s</td><td class="dimc">%s</td><td class="dimc">%s</td><td>%s</td>'
                '<td class="flat">logged</td></tr>'
                % (html.escape(c['name']), c['field'], money(c.get('from')), money(c.get('to'))))
    cls = 'down' if (pct or 0) < 0 else ('up' if (pct or 0) > 0 else 'flat')
    return ('<tr><td>%s</td><td class="dimc">%s</td><td class="dimc">$%.4f</td><td>$%.4f</td>'
            '<td class="%s">%+.1f%%</td></tr>'
            % (html.escape(c['name']), c['field'], c['from'], c['to'], cls, pct))


out_dir = os.path.join(ROOT, 'digest')
os.makedirs(out_dir, exist_ok=True)
written = []

for day in days:
    moves = by_day[day]
    cuts = [c for c in moves if (c.get('pct') or 0) < 0]
    rises = [c for c in moves if (c.get('pct') or 0) > 0]
    adds = [c for c in moves if c['field'] == 'added']
    rets = [c for c in moves if c['field'] == 'retired']
    biggest = min(cuts, key=lambda c: c['pct']) if cuts else None
    steepest = max(rises, key=lambda c: c['pct']) if rises else None

    title = 'AI model price moves — %s' % day
    desc = ('%d logged price moves on %s: %d cuts, %d rises, %d new listings, %d retirements.'
            % (len(moves), day, len(cuts), len(rises), len(adds), len(rets)))
    parts = [HEAD % (title, desc, CSS)]
    parts.append('<p class="note"><a href="/digest/">← all days</a></p>')
    parts.append('<h1>%s</h1>' % title)
    parts.append('<p class="sub">Every price move logged in OpenRouter\'s public catalogue on this date, '
                 'as published. Nothing here is inferred.</p>')
    hero = []
    if biggest:
        hero.append('<b>Deepest cut: %s, %+.1f%%</b> ($%.4f → $%.4f per million tokens).'
                    % (html.escape(biggest['name']), biggest['pct'], biggest['from'], biggest['to']))
    if steepest:
        hero.append('Steepest rise: %s, %+.1f%%.'
                    % (html.escape(steepest['name']), steepest['pct']))
    if not hero:
        hero.append('<b>Nothing moved on this date.</b> The log recorded no price changes.')
    parts.append('<div class="hero"><p>%s</p></div>' % '<br>'.join(hero))
    parts.append('<div class="grid">'
                 '<div class="card"><span class="big">%d</span><span class="lbl">moves logged</span></div>'
                 '<div class="card"><span class="big down">%d</span><span class="lbl">cuts</span></div>'
                 '<div class="card"><span class="big up">%d</span><span class="lbl">rises</span></div>'
                 '<div class="card"><span class="big">%d</span><span class="lbl">added / retired</span></div>'
                 '</div>' % (len(moves), len(cuts), len(rises), len(adds) + len(rets)))
    parts.append('<h2>All moves on %s</h2>' % day)
    parts.append('<table><tr><th>Model</th><th>Field</th><th>Was /M</th><th>Now /M</th><th>Change</th></tr>')
    parts.append('\n'.join(row(c) for c in sorted(moves, key=lambda c: (c.get('pct') is None, c.get('pct') or 0))))
    parts.append('</table>')
    parts.append('<p class="note">Cite this page as: AI Price Watch, daily price digest, %s '
                 '(ai-price-watch-beta.vercel.app/digest/%s/).</p>' % (day, day))
    parts.append('<a class="note" href="/repricing">What this is worth to a business paying for models →</a>')

    d = os.path.join(out_dir, day)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write('\n'.join(parts) + FOOT)
    written.append(day)

# archive index
parts = [HEAD % ('Daily AI model price digests',
                 'One dated page per day: every logged AI model price move. %d days of history.' % len(days),
                 CSS)]
parts.append('<h1>Every day, the moves</h1>')
parts.append('<p class="sub">%d days of logged price history, %d changes. One page per date, '
             'each citable on its own URL.</p>' % (len(days), len(CH)))
parts.append('<div class="grid">'
             '<div class="card"><span class="big">%d</span><span class="lbl">days logged</span></div>'
             '<div class="card"><span class="big">%d</span><span class="lbl">changes total</span></div>'
             '<div class="card"><span class="big">%d</span><span class="lbl">models in catalogue</span></div>'
             '<div class="card"><span class="big">%d</span><span class="lbl">moves today</span></div>'
             '</div>' % (len(days), len(CH), MODELS, len(by_day.get(days[0], []))))
parts.append('<h2>Days</h2><ul class="days">')
for day in days:
    m = by_day[day]
    c0 = len([x for x in m if (x.get('pct') or 0) < 0])
    parts.append('<li><a href="/digest/%s/">%s</a><span class="dimc">%d moves · %d cuts</span></li>'
                 % (day, day, len(m), c0))
parts.append('</ul>')
open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8').write('\n'.join(parts) + FOOT)

print('wrote digest for %d days: %s' % (len(written), ', '.join(written[:3]) + (' …' if len(written) > 3 else '')))
