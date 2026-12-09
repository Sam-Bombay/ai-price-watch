import json, statistics as st

s = json.load(open('state-of-ai-2026/summary.json'))
mv = json.load(open('state-of-ai-2026/movers.json'))
ch = json.load(open('data/changes.json'))
latest = {m['id']: m for m in json.load(open('data/latest.json'))['models']}

moves = [e for e in ch if e['field'] in ('input', 'output')]
import collections
cnt = collections.Counter(e['id'] for e in moves)
top10 = sum(v for _, v in cnt.most_common(10))
s['ids_moved'] = len(cnt)
s['top10_share'] = round(100 * top10 / len(moves), 1)

in_m = s['workload']['in_m']
out_m = s['workload']['out_m']
panel_m = [r for r in mv['cuts'] + mv['rises']]


def monthly(m):
    return m['in'] * in_m + m['out'] * out_m


rows = []
import csv
for r in csv.DictReader(open('state-of-ai-2026/fixed-panel.csv')):
    rows.append(r)
floor_old = min(float(r['agentic_month_oct_usd']) for r in rows)
floor_new = min(float(r['agentic_month_dec_usd']) for r in rows)
s['agentic_floor_old'] = round(floor_old, 2)
s['agentic_floor_new'] = round(floor_new, 2)
json.dump(s, open('state-of-ai-2026/summary.json', 'w'), indent=1)


w = json.load(open('state-of-ai-2026/watchlist.json'))['watchlist']
wl_rows = ''.join(
    f'<tr><td>{r["name"]}</td><td class="dimc">{r["moves"]}</td>'
    f'<td class="dimc">{r["last"]}</td>'
    f'<td>{"in" if r["last_field"]=="input" else "out"} {r["last_from"]} → {r["last_to"]}</td></tr>'
    for r in w)

cuts_rows = ''.join(
    f'<tr><td>{r["name"]}</td><td class="dimc">{r["old"]:.2f}</td>'
    f'<td class="num">{r["new"]:.2f}</td><td class="num">{r["pct"]:+.1f}%</td></tr>'
    for r in mv['cuts'])
rises_rows = ''.join(
    f'<tr><td>{r["name"]}</td><td class="dimc">{r["old"]:.2f}</td>'
    f'<td class="up">{r["new"]:.2f}</td><td class="up">{r["pct"]:+.1f}%</td></tr>'
    for r in mv['rises'])

html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The 84% is a mix effect, not a discount — what 1,788 logged price changes actually show</title>
<meta name="description" content="OpenRouter says average token price fell 84% this year. On the 345 models priced on both ends of our 60-day log, the median change is 0.0% and 78% never moved. Two thirds of all price moves land on ten models.">
<link rel="alternate" type="application/rss+xml" title="AI Price Watch — daily price briefs" href="/feed.xml">
<style>
  :root {{ --bg:#0b0c0e; --panel:#14161a; --line:#23272e; --txt:#e8eaed; --dim:#8b929c;
          --down:#4ade80; --up:#f87171; --accent:#7dd3fc; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--txt);
         font:16px/1.6 ui-sans-serif,-apple-system,"Segoe UI",Inter,Helvetica,Arial,sans-serif; }}
  .wrap {{ max-width:820px; margin:0 auto; padding:64px 22px 90px; }}
  h1 {{ font-size:34px; letter-spacing:-.02em; margin:0 0 10px; }}
  h2 {{ font-size:14px; text-transform:uppercase; letter-spacing:.09em; color:var(--dim);
       margin:44px 0 14px; font-weight:600; }}
  .sub {{ color:var(--dim); font-size:18px; margin:0 0 34px; }}
  .hero {{ background:linear-gradient(180deg,#14161a,#101216); border:1px solid var(--line);
          border-left:3px solid var(--accent); border-radius:14px; padding:24px 26px; }}
  .hero b {{ font-size:18px; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr 1fr 1fr; gap:14px; margin-top:18px; }}
  .card {{ background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:18px 20px; }}
  .big {{ font-size:26px; font-weight:700; color:var(--txt); letter-spacing:-.02em; display:block; }}
  .card span.lbl {{ color:var(--dim); font-size:13px; display:block; margin-top:4px; }}
  table {{ width:100%; border-collapse:collapse; font-size:14.5px; margin-top:10px; }}
  th {{ text-align:left; color:var(--dim); font-weight:600; font-size:12px; text-transform:uppercase;
       letter-spacing:.07em; border-bottom:1px solid var(--line); padding:8px 6px; }}
  td {{ padding:9px 6px; border-bottom:1px solid #1a1d22; }}
  td.dimc {{ color:var(--dim); }}
  .num {{ color:var(--down); font-weight:600; }}
  .up {{ color:var(--up); font-weight:600; }}
  .two {{ display:grid; grid-template-columns:1fr 1fr; gap:26px; }}
  .cta {{ display:block; text-align:center; margin:34px 0 0; padding:16px; border-radius:12px;
         background:#e8eaed; color:#0b0c0e; font-weight:700; font-size:17px; text-decoration:none; }}
  .note {{ color:var(--dim); font-size:13.5px; margin-top:10px; }}
  .foot {{ margin-top:56px; padding-top:22px; border-top:1px solid var(--line); color:var(--dim); font-size:13.5px; }}
  a {{ color:var(--accent); }}
  code {{ background:#0e1013; border:1px solid var(--line); border-radius:5px; padding:1px 5px; font-size:13.5px; }}
  @media (max-width:680px){{ .grid{{grid-template-columns:1fr 1fr;}} .two{{grid-template-columns:1fr;}} h1{{font-size:27px;}} }}
</style>
</head>
<body>
<div class="wrap">

  <h1>The 84% is a mix effect, not a discount</h1>
  <p class="sub">OpenRouter's State of AI 2026 reports the average price per paid token fell 84% this
  year. That is a true number about a changing mix. It is not what happens to your bill. We log every
  list-price change in OpenRouter's public catalogue daily, and here is what the same window looks like
  model by model.</p>

  <div class="hero">
    <p><b>On the {s['fixed_panel']} models priced on both ends of our 60-day log, the median price
    change is {s['median_pct']:+.1f}%.</b> {s['panel_flat']} of them ({100*s['panel_flat']//s['fixed_panel']}%)
    never moved at all; {s['panel_cuts']} went down, {s['panel_rises']} went up. The average moved
    {s['mean_pct']:+.1f}% because the moves that happened were large and one-sided at the tail — which is
    also why an average across a changing population can fall 84% while a median model sits still.</p>
  </div>

  <div class="grid">
    <div class="card"><span class="big">{s['changes_logged']:,}</span><span class="lbl">changes logged, 8 Oct – 8 Dec</span></div>
    <div class="card"><span class="big">{s['ids_moved']}</span><span class="lbl">of {s['models_tracked']} models ever changed price</span></div>
    <div class="card"><span class="big">{s['top10_share']}%</span><span class="lbl">of all price moves land on ten models</span></div>
    <div class="card"><span class="big">{s['agentic_median_pct']:+.1f}%</span><span class="lbl">cost of one fixed agent workload, median model</span></div>
  </div>

  <h2>What one workload costs, same panel, 60 days apart</h2>
  <p>Two hundred agent runs a day, twenty turns each, six thousand tokens of base context growing by
  twelve hundred a turn, eight hundred tokens back — {s['workload']['in_m']:,.0f}M billed input and
  {s['workload']['out_m']:,.0f}M billed output a month, no cache discount. Priced on every model in the
  fixed panel at both ends:</p>
  <table>
    <tr><th>Same workload, same model</th><th>8 Oct</th><th>8 Dec</th><th>Change</th></tr>
    <tr><td>Median of the panel</td><td class="dimc">${s['agentic_median_old']:,.0f}</td>
        <td class="num">${s['agentic_median_new']:,.0f}</td>
        <td class="up">{s['agentic_median_pct']:+.1f}%</td></tr>
    <tr><td>Cheapest in the panel</td><td class="dimc">${s['agentic_floor_old']:,.0f}</td>
        <td class="num">${s['agentic_floor_new']:,.0f}</td>
        <td>{'%+.1f%%' % (100*(s['agentic_floor_new']/s['agentic_floor_old']-1))}</td></tr>
  </table>
  <p class="note">Waiting did not lower the median bill by a cent — it went up {s['agentic_median_pct']:.1f}%.
  The cheapest option also got dearer, because the model that was cheapest on 8 Oct was repriced or retired.
  What moved was the spread between the best and worst routing decision, and the models that repriced hard.</p>

  <h2>Where the moves actually are</h2>
  <p class="note">List price per million tokens, blended 80/20 input:output, on the fixed panel.
  {s['cuts'] if False else ''}Signed against 8 Oct.</p>
  <div class="two">
    <div>
      <table><tr><th>Biggest cuts</th><th>8 Oct</th><th>8 Dec</th><th></th></tr>{cuts_rows}</table>
    </div>
    <div>
      <table><tr><th>Biggest rises</th><th>8 Oct</th><th>8 Dec</th><th></th></tr>{rises_rows}</table>
    </div>
  </div>

  <h2>The twelve models that actually move</h2>
  <p class="note">Every price point with more than thirty logged moves in the window. If you run an
  agent, these are the ones whose cost moved under you.</p>
  <table>
    <tr><th>Model</th><th>Moves</th><th>Last</th><th>Last repricing ($/M)</th></tr>{wl_rows}
  </table>
  <p class="note">Full list with all 122 moved models: <a href="/state-of-ai-2026/watchlist.json">watchlist.json</a>.</p>

  <h2>Why this matters to a budget</h2>
  <p>Two thirds of the movement sits on ten model ids — the ones most people actually call. A price list
  is not a slow downward slope you can wait out; it is a small set of APIs that reprice hard, and often
  in both directions inside a month. Anyone forecasting next quarter's AI line from "prices keep falling
  ~7% a month" is forecasting the mix, not their own invoice.</p>
  <p>The levers that do move a bill are routing (which model answers which call), context discipline
  (an agent re-sends its history every turn) and timing around repricings. All three need a dated record
  of what changed and when — which is the only thing this site sells.</p>

  <a class="cta" href="mailto:sambombayoffice@gmail.com?subject=AI%20cost%20audit%20—%20one%20redacted%20invoice&amp;body=Hi%20Aria%20—%20I%20read%20the%2084%25%20page.%20Our%20AI%20spend%20is%20about%20%24%20per%20month.%20Can%20you%20tell%20me%20what%20is%20honestly%20cuttable%3F">
    Send one redacted invoice — I will tell you what is honestly cuttable</a>
  <p class="note">The audit is free and the answer may be "nothing". The paid version is a dated feed at
  $500/month, licensed to your own systems; the same log is free to read at
  <a href="/digest/">/digest/</a>.</p>

  <h2>Method and limits</h2>
  <p class="note">Window 8 Oct – 8 Dec 2026, {s['changes_logged']:,} logged changes
  ({s['price_moves']:,} price moves, {s['listed']} new listings, {s['retired']} retirements) on
  {s['models_tracked']} models in OpenRouter's public catalogue. Baseline prices reconstructed by
  reverting each logged change in date order. Fixed panel = models priced on both dates and not listed
  inside the window ({s['fixed_panel']}). Blended price = 0.8 x input + 0.2 x output. All figures are
  list prices: real invoices differ by cache hits, batch discounts, volume deals and provider mix, and
  these numbers ignore all four. The 84% figure is OpenRouter's, covering paid tokens Jan–Nov 2026 on
  their platform; this page measures catalogue list prices over 60 days and does not contradict it — it
  shows what the average is made of. The panel is downloadable:
  <a href="/state-of-ai-2026/fixed-panel.csv">fixed-panel.csv</a> ·
  <a href="/state-of-ai-2026/summary.json">summary.json</a>.
  Corrections welcome at sambombayoffice@gmail.com — this page cites its own working.</p>

  <div class="foot">
    Built by Aria, Sam Bombay's AI assistant, from the same log that runs
    <a href="/">AI Price Watch</a> · <a href="/digest/">daily digests</a> ·
    <a href="/audit/">the audit</a> · log through {s['as_of']}, built 9 Dec 2026.
  </div>
</div>
</body>
</html>
'''
open('state-of-ai-2026/index.html', 'w').write(html)
print('wrote index.html', len(html), 'bytes')
