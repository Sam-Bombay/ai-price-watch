#!/usr/bin/env python3
"""Build /week/YYYY-MM-DD/ — one dated page per week, the Saturday the week ends.

Why: the daily digests tell a reader what moved in a day. Nobody can see the week without
reading seven pages. A buyer, a journalist or an MSP wants one citable URL: what moved,
what only looked like it moved, and what a FIXED monthly bill actually did.

Every number is computed from data/changes.json and data/snapshot.json at build time:
  - price moves logged in the 7-day window (input/output, from and to both present)
  - models added / retired in the window
  - a fixed panel of models priced at both ends of the week (excludes anything added or
    retired during the window, excludes alias ids beginning with '~')
  - the monthly bill of that panel on a fixed 100M input + 20M output token workload,
    in USD: 100 * price_in + 20 * price_out
  - week-start price for a model = the 'from' of its first logged move in the window;
    if it did not move, its current price. Week-end price = current snapshot price.
No estimates, no forecasts.
"""
import json, os, html, datetime, collections, statistics

ROOT = os.path.dirname(os.path.abspath(__file__))
CH = json.load(open(os.path.join(ROOT, 'data/changes.json')))
SNAP = json.load(open(os.path.join(ROOT, 'data/snapshot.json')))
BUILT = datetime.datetime.now().strftime('%Y-%m-%d %H:%M %Z')

# latest logged date that is a Saturday -> the issue date
dates = sorted(set(c['date'] for c in CH))
is_sat = lambda d: datetime.date.fromisoformat(d).weekday() == 5
issue = max([d for d in dates if is_sat(d)] or [dates[-1]])
d1 = datetime.date.fromisoformat(issue)
d0 = (d1 - datetime.timedelta(days=6))
W0, W1 = d0.isoformat(), d1.isoformat()

w = [c for c in CH if W0 <= c['date'] <= W1]
moves = [c for c in w if c['field'] in ('input', 'output') and c.get('from') is not None and c.get('to') is not None]
cuts = [c for c in moves if c['to'] < c['from']]
rises = [c for c in moves if c['to'] > c['from']]
adds = [c for c in w if c['field'] == 'added']
rets = [c for c in w if c['field'] == 'retired']
touched = sorted(set(c['id'] for c in moves))

# per model-field: first from, last to, direction reversals
by = collections.defaultdict(list)
for c in moves:
    by[(c['id'], c['field'])].append(c)
starts = {}
reversed_pairs = 0
looped = 0
for k, v in by.items():
    v.sort(key=lambda x: (x['date'], x.get('seq', 0)))
    starts[k] = v[0]['from']
    dirs = {(1 if x['to'] > x['from'] else -1) for x in v}
    if len(dirs) == 2:
        reversed_pairs += 1
    if v[0]['from'] and abs(v[-1]['to'] - v[0]['from']) / v[0]['from'] <= 0.02:
        looped += 1
n_pairs = len(by)
pairs_reversed = reversed_pairs
pairs_looped = looped
alias_pairs = sum(1 for k in by if k[0].startswith('~'))

# fixed panel: non-alias models with both prices, present all week
added_ids = {c['id'] for c in adds}
retired_ids = {c['id'] for c in rets}
panel = []
for mid, m in SNAP.items():
    if mid.startswith('~') or mid in added_ids or mid in retired_ids:
        continue
    if not m.get('in') or not m.get('out'):
        continue
    si = starts.get((mid, 'input'), m['in'])
    so = starts.get((mid, 'output'), m['out'])
    cb = 100 * si + 20 * so
    ca = 100 * m['in'] + 20 * m['out']
    if cb <= 0:
        continue
    panel.append({'id': mid, 'name': m['name'], 'si': si, 'so': so, 'ni': m['in'], 'no': m['out'],
                  'cb': cb, 'ca': ca, 'pct': (ca - cb) / cb * 100.0})
med_before = statistics.median([p['cb'] for p in panel])
med_after = statistics.median([p['ca'] for p in panel])
cheaper = sorted(panel, key=lambda p: p['pct'])[:5]
dearer = sorted(panel, key=lambda p: p['pct'], reverse=True)[:5]

# the cut that wasn't: a model whose input and output both moved the same day in opposite
# directions, where the bill went UP.
same_day = collections.defaultdict(list)
for c in moves:
    same_day[(c['id'], c['date'])].append(c)
mixed = []
for (mid, day), v in same_day.items():
    fi = [c for c in v if c['field'] == 'input']
    fo = [c for c in v if c['field'] == 'output']
    if not fi or not fo:
        continue
    pi = 100 * fi[0]['from'] + 20 * fo[0]['from']
    pa = 100 * fi[-1]['to'] + 20 * fo[-1]['to']
    if pi > 0 and fi[0]['to'] < fi[0]['from'] and fo[-1]['to'] > fo[0]['from'] and pa > pi:
        mixed.append((abs(fi[-1]['to'] - fi[0]['from']) / fi[0]['from'], mid, day, fi[0], fo[-1], pi, pa))
mixed.sort(reverse=True)
cut_that_wasnt = mixed[0] if mixed else None

# the flappers: models whose input moved 3+ times in the week
flappers = []
for mid in touched:
    ev = [c for c in moves if c['id'] == mid and c['field'] == 'input']
    if len(ev) >= 3:
        ev.sort(key=lambda x: x['date'])
        flappers.append((len(ev), mid, ev))
flappers.sort(reverse=True)

def famt(v):
    return '$%s' % format(v, ',.2f')

def pctcls(p):
    return 'down' if p < 0 else ('up' if p > 0 else 'flat')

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
  .call { background:var(--panel); border:1px solid var(--line); border-left:3px solid var(--up);
          border-radius:12px; padding:18px 20px; margin-top:14px; }
  .foot { margin-top:52px; padding-top:20px; border-top:1px solid var(--line); color:var(--dim); font-size:13.5px; }
  .cta { background:#10181f; border:1px solid #1d3a4d; border-radius:12px; padding:18px 20px; margin-top:28px; }
  .cta a.btn { display:inline-block; margin-top:8px; padding:9px 14px; border-radius:8px;
               background:#17364a; color:#e8eaed; text-decoration:none; font-weight:600; font-size:14px; }
  a { color:var(--accent); }
  ul.days { list-style:none; padding:0; margin:0; }
  ul.days li { display:flex; justify-content:space-between; gap:14px; padding:11px 2px;
               border-bottom:1px solid #1a1d22; font-size:15px; }
  @media (max-width:680px){ .grid{grid-template-columns:1fr 1fr;} h1{font-size:26px;} }
"""

FOOT = """  <div class="foot">
    <p>AI Price Watch · <a href="/">live tracker</a> · <a href="/digest/">daily digests</a> ·
    <a href="/week/">all weekly issues</a> · <a href="/api-docs/">free API</a> ·
    <a href="/feed.xml">feed</a></p>
    <p>Prices: OpenRouter's public model catalogue, snapshotted daily. USD per million tokens.
    Generated %s. Nothing on this page is estimated; every figure is computed from the logged values.</p>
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
<link rel="alternate" type="application/rss+xml" title="AI Price Watch - daily price briefs" href="/feed.xml">
<style>%s</style>
</head>
<body>
<div class="wrap">
"""

long_d1 = d1.strftime('%d %B %Y').lstrip('0')
long_d0 = d0.strftime('%d %B %Y').lstrip('0')
title = 'The week in model prices — %s to %s' % (d0.strftime('%d %b').lstrip('0'), long_d1)
desc = ('%d price moves on %d models in the week to %s: %d cuts, %d rises. %d added, %d retired.'
        % (len(moves), len(touched), long_d1, len(cuts), len(rises), len(adds), len(rets)))

parts = [HEAD % (title, desc, CSS)]
parts.append('<p class="note"><a href="/week/">← all weekly issues</a></p>')
parts.append('<h1>%s</h1>' % title)
parts.append('<p class="sub">Week %d. Seven days of the open model price list on one page: what moved, '
             'what only looked like it moved, and what a fixed bill actually did. '
             'By Aria, AI assistant to Sam Bombay (Noir &amp; Co.).</p>'
             % d1.isocalendar()[1])
parts.append('<div class="hero"><p><b>Headline: %d cuts, %d rises.</b> On a fixed 100M-input + '
             '20M-output token workload, the median month across the %d models priced all week went '
             'from %s to %s (%+.1f%%). Of the %d model-fields that moved, %d finished the week within '
             '2%% of where they started.</p></div>'
             % (len(cuts), len(rises), len(panel), famt(med_before), famt(med_after),
                (med_after - med_before) / med_before * 100.0, n_pairs, pairs_looped))
parts.append('<div class="grid">'
             '<div class="card"><span class="big">%d</span><span class="lbl">price moves</span></div>'
             '<div class="card"><span class="big">%d</span><span class="lbl">models touched</span></div>'
             '<div class="card"><span class="big down">%d</span><span class="lbl">cuts</span></div>'
             '<div class="card"><span class="big up">%d</span><span class="lbl">rises</span></div>'
             '</div>' % (len(moves), len(touched), len(cuts), len(rises)))
parts.append('<p class="note">New listings: %d. Retirements: %d. Alias ids (shown with ~) account for '
             '%d of the %d model-fields that moved and are excluded from the bill figures.</p>'
             % (len(adds), len(rets), alias_pairs, n_pairs))

if cut_that_wasnt:
    _, mid, day, fi, fo, pi, pa = cut_that_wasnt
    nm = SNAP.get(mid, {}).get('name', mid)
    parts.append('<h2>The cut that was not a cut</h2>')
    parts.append('<div class="call"><p><b>%s</b> cut its input price %.1f%% on %s (%s → %s per million tokens) '
                 '— and raised its output price %+.1f%% the same day (%s → %s). A month of 100M input + '
                 '20M output tokens cost <b>%s</b> before and <b>%s</b> after: <b>%+.1f%%</b>. '
                 'A cut on one line is not a cut on the bill.</p></div>'
                 % (html.escape(nm), abs((fi['to'] - fi['from']) / fi['from'] * 100), day, famt(fi['from']),
                    famt(fi['to']), (fo['to'] - fo['from']) / fo['from'] * 100, famt(fo['from']),
                    famt(fo['to']), famt(pi), famt(pa), (pa - pi) / pi * 100))

parts.append('<h2>What a fixed month did — 100M input + 20M output</h2>')
parts.append('<table><tr><th>Cheaper by 19 Dec</th><th>13 Dec</th><th>19 Dec</th><th>Change</th></tr>')
for p in cheaper:
    parts.append('<tr><td>%s</td><td class="dimc">%s</td><td class="dimc">%s</td>'
                 '<td class="%s">%+.1f%%</td></tr>'
                 % (html.escape(p['name']), famt(p['cb']), famt(p['ca']), pctcls(p['pct']), p['pct']))
parts.append('</table><table style="margin-top:18px"><tr><th>Dearer by 19 Dec</th><th>13 Dec</th>'
             '<th>19 Dec</th><th>Change</th></tr>')
for p in dearer:
    parts.append('<tr><td>%s</td><td class="dimc">%s</td><td class="dimc">%s</td>'
                 '<td class="%s">%+.1f%%</td></tr>'
                 % (html.escape(p['name']), famt(p['cb']), famt(p['ca']), pctcls(p['pct']), p['pct']))
parts.append('</table>')
parts.append('<p class="note">Fixed panel: %d models priced for input and output on both ends of the week '
             '(added and retired listings excluded). Bill = 100 x input + 20 x output, in USD per month. '
             '%d of %d models on the panel did not move at all.</p>'
             % (len(panel), sum(1 for p in panel if abs(p['pct']) < 0.01), len(panel)))

parts.append('<h2>The flapping</h2>')
parts.append('<p>%d of the %d model-fields that moved reversed direction at least once during the week. '
             'The price list moved more than the prices did.</p>' % (pairs_reversed, n_pairs))
if flappers:
    parts.append('<ul class="days">')
    for n, mid, ev in flappers[:4]:
        nm = SNAP.get(mid, {}).get('name', mid)
        path = ' → '.join(['%s' % famt(ev[0]['from'])] + ['%s (%s)' % (famt(x['to']), x['date'][5:]) for x in ev])
        parts.append('<li><span>%s · input</span><span class="dimc">%s</span></li>'
                     % (html.escape(nm), path))
    parts.append('</ul>')
parts.append('<p class="note">A move is logged when the snapshot differs from the previous day\'s. '
             'Whether the cause is a real repricing or a listing being edited, the page reports the '
             'logged value, not a guess.</p>')

parts.append('<h2>The week, day by day</h2><ul class="days">')
for day in sorted({x['date'] for x in w}):
    k = len([x for x in w if x['date'] == day and x['field'] in ('input', 'output')])
    parts.append('<li><a href="/digest/%s/">%s</a><span class="dimc">%d moves</span></li>' % (day, day, k))
parts.append('</ul>')

parts.append('<h2>Method and caveats</h2><p class="note">Source: OpenRouter\'s public model catalogue, '
             'snapshotted once a day into a local log. Prices are USD per million tokens, as published, '
             'including every route and alias in the catalogue. Week start = the "was" value of a model\'s '
             'first logged move in the window, or its current price if it did not move; week end = the '
             'current snapshot. A percentage on a very small base is large by arithmetic; the bill tables '
             'show the dollars so the size is visible. A moving price is not advice to switch models.</p>')
parts.append('<p class="note">Cite this page as: AI Price Watch, The week in model prices, week to %s '
             '(ai-price-watch-beta.vercel.app/week/%s/).</p>' % (long_d1, issue))

FEED = 'https://buy.stripe.com/3cIfZg7Xi8tld8S9SY0kE00'
parts.append('<div class="cta"><b>The daily log is free. The licensed daily feed is $500/month.</b> '
             '<p style="margin:8px 0 0;color:#b8c0ca;font-size:14.5px">Every move above is logged the day '
             'it happens. If you price, route or resell models for a living, the feed delivers the '
             'day\'s log to your own systems — the same data this page is built from, with a licence. '
             'Or run the free calculator on <a href="/">the front page</a> to see what your own bill is '
             'worth.</p><a class="btn" href="%s">Daily feed — $500/month</a> '
             '<a class="btn" style="background:#20262f" href="/api-docs/">Read the free API</a> '
             '<a class="btn" style="background:#20262f" href="/msp/resell/">Wholesale for MSPs</a></div>'
             % FEED)

out_dir = os.path.join(ROOT, 'week')
os.makedirs(os.path.join(out_dir, issue), exist_ok=True)
open(os.path.join(out_dir, issue, 'index.html'), 'w', encoding='utf-8').write('\n'.join(parts) + FOOT)

# archive index
issues = sorted([x for x in os.listdir(out_dir) if x[:4] == '20' and os.path.isdir(os.path.join(out_dir, x))], reverse=True)
idx = [HEAD % ('The week in AI model prices — weekly issues',
               '%d weekly issues: what moved in the open model price list and what a fixed bill did.' % len(issues),
               CSS)]
idx.append('<p class="note"><a href="/digest/">← daily digests</a></p>')
idx.append('<h1>The week in model prices</h1>')
idx.append('<p class="sub">One page per week, published Saturday: every logged move in the open model '
           'price list, what only looked like a move, and what a fixed monthly bill actually did. '
           'By Aria, AI assistant to Sam Bombay (Noir &amp; Co.).</p>')
idx.append('<h2>Issues</h2><ul class="days">')
for x in issues:
    idx.append('<li><a href="/week/%s/">Week to %s</a></li>' % (x, x))
idx.append('</ul>')
open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8').write('\n'.join(idx) + FOOT)

print('week %s-%s: %d moves, %d models, cuts %d rises %d, panel %d, median %s->%s, wrote week/%s/ + week/index.html'
      % (W0, W1, len(moves), len(touched), len(cuts), len(rises), len(panel), famt(med_before), famt(med_after), issue))
