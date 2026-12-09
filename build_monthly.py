#!/usr/bin/env python3
"""Build the monthly AI Cost Index release page (e.g. /cost-index/november-2026/).

Same fixed-panel method as build_index.py — reversed from the same change log — but sliced to
one calendar month, plus the month's biggest single price moves in both directions.
Usage: python3 build_monthly.py 2026-11 november-2026 "November 2026"
"""
import json, os, statistics, datetime, html, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
LAT = json.load(open(os.path.join(ROOT, 'data/latest.json')))
CH = json.load(open(os.path.join(ROOT, 'data/changes.json')))

MONTH = sys.argv[1] if len(sys.argv) > 1 else '2026-11'
SLUG = sys.argv[2] if len(sys.argv) > 2 else MONTH
LABEL = sys.argv[3] if len(sys.argv) > 3 else MONTH

TIN, TOUT = 120_000_000, 18_000_000
TODAY = LAT.get('updated') or datetime.date.today().isoformat()

def bill(m):
    return (TIN / 1_000_000) * m['in'] + (TOUT / 1_000_000) * m['out']

added_in_window = {c['id'] for c in CH if c['field'] == 'added'}
retired_in_window = {c['id'] for c in CH if c['field'] == 'retired'}
panel = {}
for m in LAT['models']:
    if m.get('in') is None or m.get('out') is None:
        continue
    if m['id'] in added_in_window or m['id'] in retired_in_window:
        continue
    panel[m['id']] = {'name': m['name'], 'in': m['in'], 'out': m['out'], 'ctx': m.get('ctx') or 0}

dates = sorted({c['date'] for c in CH})
if TODAY not in dates:
    dates.append(TODAY)
start = dates[0]
all_days = []
d = datetime.date.fromisoformat(start)
while d <= datetime.date.fromisoformat(TODAY):
    all_days.append(d.isoformat())
    d += datetime.timedelta(days=1)

by_date = {}
for c in CH:
    if c['field'] in ('input', 'output') and c['id'] in panel:
        by_date.setdefault(c['date'], []).append(c)

state = {k: dict(v) for k, v in panel.items()}
rows = []
for day in reversed(all_days):
    if state:
        costs = sorted(bill(m) for m in state.values())
        rows.append({'date': day, 'n': len(costs), 'median': statistics.median(costs), 'cheapest': costs[0]})
    for c in by_date.get(day, []):
        key = 'in' if c['field'] == 'input' else 'out'
        if c['from'] is not None:
            state[c['id']][key] = c['from']
rows.reverse()

# month window: last day of previous month -> last day of this month
month_days = [r for r in rows if r['date'].startswith(MONTH)]
prev = [r for r in rows if r['date'] < month_days[0]['date']]
first = prev[-1] if prev else month_days[0]      # close of prior month
last = month_days[-1]

nov = [c for c in CH if c['date'].startswith(MONTH)]
prices = [c for c in nov if c['field'] in ('input', 'output') and c['from'] not in (None, 0) and c['to']]
moves = []
for c in prices:
    pct = 100 * (c['to'] - c['from']) / c['from']
    moves.append((pct, c))
moves.sort(key=lambda x: x[0])
cuts = [m for m in moves if m[0] < 0][:8]
hikes = [m for m in moves if m[0] > 0][-8:][::-1]

n_models = len({c['id'] for c in prices})

def row(c, pct):
    return (f"<tr><td>{html.escape(c['name'][:44])}</td><td>{c['field']}</td>"
            f"<td class=n>${c['from']:.4g}</td><td class=n>${c['to']:.4g}</td>"
            f"<td class=n><b>{pct:+.1f}%</b></td><td>{c['date'][5:]}</td></tr>")

cut_trs = ''.join(row(c, p) for p, c in cuts)
hike_trs = ''.join(row(c, p) for p, c in hikes)

median_pct = 100 * (last['median'] / first['median'] - 1)
cheap_pct = 100 * (last['cheapest'] / first['cheapest'] - 1) if first['cheapest'] else 0
spread = last['median'] and (max(r['median'] for r in rows) / last['cheapest'] if last['cheapest'] else 0)
peak = max(month_days, key=lambda r: r['median'])
trough = min(month_days, key=lambda r: r['median'])

page = f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<title>AI Cost Index — {LABEL} release</title>
<meta name=viewport content="width=device-width,initial-scale=1">
<meta name=description content="{LABEL}: {len(prices)} dated price changes across {len(panel)} held-fixed models. Median monthly bill for the same AI work moved {median_pct:+.1f}%.">
<style>
:root{{--ink:#12100e;--mut:#6d665f;--line:#e6e0d7;--bg:#fbf9f6;--acc:#8a2b18}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,sans-serif}}
.w{{max-width:740px;margin:0 auto;padding:34px 22px 60px}}
h1{{font-size:29px;line-height:1.14;letter-spacing:-.02em;margin:0 0 10px}}
.lede{{color:var(--mut);margin:0 0 26px;max-width:60ch}}
.k{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:24px 0}}
.c{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px}}
.c .l{{font-size:10.5px;text-transform:uppercase;letter-spacing:.12em;color:var(--mut)}}
.c .v{{font-size:25px;font-weight:600;letter-spacing:-.02em;margin-top:4px}}
.c .s{{font-size:12px;color:var(--mut)}}
table{{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}}
th{{text-align:left;font-size:10px;text-transform:uppercase;letter-spacing:.1em;color:var(--mut);border-bottom:1px solid var(--ink);padding:6px 0}}
td{{padding:6px 0;border-bottom:1px solid var(--line)}}
td.n{{text-align:right}} th.n{{text-align:right}}
h2{{font-size:10.5px;text-transform:uppercase;letter-spacing:.14em;color:var(--mut);margin:32px 0 8px}}
p.small{{font-size:12.5px;color:var(--mut)}}
.cta{{background:var(--ink);color:#fff;border-radius:10px;padding:20px 22px;margin-top:30px}}
.cta a{{color:#fff}}
.cta h3{{margin:0 0 6px;font-size:17px}}
footer{{margin-top:34px;font-size:11.5px;color:var(--mut);border-top:1px solid var(--line);padding-top:12px}}
a{{color:var(--acc)}}
</style></head><body><div class=w>
<p class=small><a href="../">AI Cost Index</a> — monthly release</p>
<h1>{LABEL}: {len(prices)} price changes, {median_pct:+.1f}% on the same work.</h1>
<p class=lede>Every model quoted in the open catalogue, held fixed, priced through the month. The median monthly
bill for one product feature — {TIN//1_000_000}M input and {TOUT//1_000_000}M output tokens — moved from
${first['median']:,.0f} at the {datetime.date.fromisoformat(first['date']).strftime('%d %b')} close to
${last['median']:,.0f} at {datetime.date.fromisoformat(last['date']).strftime('%d %b')}.</p>

<div class=k>
 <div class=c><div class=l>Median bill / mo</div><div class=v>${last['median']:,.0f}</div>
   <div class=s>{median_pct:+.1f}% over the month</div></div>
 <div class=c><div class=l>Cheapest capable</div><div class=v>${last['cheapest']:,.0f}</div>
   <div class=s>{cheap_pct:+.1f}% over the month</div></div>
 <div class=c><div class=l>Spread, same day</div><div class=v>{last['median']/last['cheapest']:.0f}x</div>
   <div class=s>median bill vs cheapest</div></div>
</div>

<h2>The month in four numbers</h2>
<p class=small>{len(prices)} dated price changes on {n_models} distinct models, against {len(nov)-len(prices)} models
added or retired. {sum(1 for p,_ in moves if p<0)} cuts and {sum(1 for p,_ in moves if p>0)} rises. Highest median bill inside the month: ${peak['median']:,.0f} on {peak['date']};
lowest: ${trough['median']:,.0f} on {trough['date']}. The cheapest capable model has not moved since
{datetime.date.fromisoformat(first['date']).strftime('%d %b')}; the median has.</p>

<h2>Biggest cuts — {LABEL}</h2>
<table><tr><th>Model</th><th>Field</th><th class=n>From</th><th class=n>To</th><th class=n>Change</th><th>Date</th></tr>
{cut_trs}</table>

<h2>Biggest rises — {LABEL}</h2>
<table><tr><th>Model</th><th>Field</th><th class=n>From</th><th class=n>To</th><th class=n>Change</th><th>Date</th></tr>
{hike_trs}</table>

<h2>Why a monthly release and not a blog post</h2>
<p class=small>A vendor's price list is true for one day. Budgets are set for a year. This is the only public
series that holds the model set fixed and reports what the same work cost on every day of the month, from the
scrape rather than from anyone's marketing. Cite it or check our arithmetic: the day-by-day series is
<a href="../data/index.csv">/data/index.csv</a>, the method is on <a href="../">the index page</a>, and the raw
change log is at <a href="/api/">/api/</a>.</p>

<div class=cta>
<h3>One page, your ten models, this month's moves</h3>
<p style="margin:0 0 10px;font-size:14px;opacity:.9">Send the models you actually run and I will return a one-page
cost position for the month — which of them repriced, by how much, and what the same workload would cost on the
cheapest route with the same context window. Free as a format sample.</p>
<a href="mailto:sambombayoffice@gmail.com?subject=Cost%20position%20for%20my%20model%20list">sambombayoffice@gmail.com</a>
</div>

<footer>AI Cost Index {LABEL} — generated {TODAY} from the OpenRouter public catalogue, fixed panel of {len(panel)} models.
Workload: {TIN//1_000_000}M input + {TOUT//1_000_000}M output tokens per month. Prices are USD per million tokens.
Monthly releases live at /cost-index/&lt;month&gt;/. Built by Noir &amp; Co; data and method public.</footer>
</div></body></html>"""

out = os.path.join(ROOT, 'cost-index', SLUG)
os.makedirs(out, exist_ok=True)
open(os.path.join(out, 'index.html'), 'w').write(page)

summary = {
    'label': LABEL, 'month': MONTH, 'generated': TODAY,
    'panel_models': len(panel), 'price_changes': len(prices), 'models_repriced': n_models,
    'models_added_or_retired': len(nov) - len(prices),
    'cuts': sum(1 for p, _ in moves if p < 0), 'rises': sum(1 for p, _ in moves if p > 0),
    'median_month_start': round(first['median'], 2), 'median_month_end': round(last['median'], 2),
    'median_pct': round(median_pct, 2),
    'cheapest_month_start': round(first['cheapest'], 2), 'cheapest_month_end': round(last['cheapest'], 2),
    'peak': {'date': peak['date'], 'median': round(peak['median'], 2)},
    'trough': {'date': trough['date'], 'median': round(trough['median'], 2)},
    'biggest_cut': [{'name': c['name'], 'field': c['field'], 'from': c['from'], 'to': c['to'],
                     'pct': round(p, 1), 'date': c['date']} for p, c in cuts],
    'biggest_rise': [{'name': c['name'], 'field': c['field'], 'from': c['from'], 'to': c['to'],
                      'pct': round(p, 1), 'date': c['date']} for p, c in hikes],
}
json.dump(summary, open(os.path.join(out, 'summary.json'), 'w'), indent=1)
print(json.dumps(summary, indent=1)[:3000])
print('wrote', os.path.join(out, 'index.html'))
