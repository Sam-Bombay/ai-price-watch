#!/usr/bin/env python3
"""Build /credits — a decoder for the price of a credit.

Buyer: platforms that sell AI as credits/tokens (usage-based billing, MSP portals, agency
prepaid packs). Their customer sees "1,000 credits", not a model price. This page turns a
credit into $/1M tokens and shows how often the model behind a credit line repriced.

Everything computed from data/latest.json + data/changes.json. No estimates.
"""
import json, os, datetime, html
from collections import defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
LAT = json.load(open(os.path.join(ROOT, 'data/latest.json')))
CH = json.load(open(os.path.join(ROOT, 'data/changes.json')))
TODAY = LAT.get('updated') or datetime.date.today().isoformat()
CUT = (datetime.date.fromisoformat(TODAY) - datetime.timedelta(days=30)).isoformat()

moves = defaultdict(list)
for c in CH:
    if c['date'] >= CUT and c['field'] in ('input', 'output') and c['from'] and c['to']:
        moves[c['name']].append(c)

rows = []
alias_rows = []
for name, cs in moves.items():
    swing = max(abs(100 * (c['to'] - c['from']) / c['from']) for c in cs)
    rec = {'name': name, 'n': len(cs), 'swing': swing,
           'last': max(c['date'] for c in cs)}
    # "Latest" entries are routing aliases: they legitimately re-point when a new model ships,
    # so their move counts are not a vendor repricing decision. Counted separately.
    (alias_rows if name.endswith('Latest') else rows).append(rec)
rows.sort(key=lambda r: (-r['n'], -r['swing']))
repriced = len(rows) + len(alias_rows)
three_plus = sum(1 for r in rows + alias_rows if r['n'] >= 3)
median_moves = sorted(r['n'] for r in rows + alias_rows)
median_moves = median_moves[len(median_moves) // 2] if median_moves else 0

TIN, TOUT = 120_000_000, 18_000_000

def bill(m):
    return (TIN / 1_000_000) * m['in'] + (TOUT / 1_000_000) * m['out']

capable = [m for m in LAT['models']
           if m.get('in') is not None and m.get('out') is not None and (m.get('ctx') or 0) >= 100000]
cheapest = min(capable, key=bill) if capable else None
# blended $/1M over the standard workload mix (120M in : 18M out = 138M tokens)
ref_blend = (bill(cheapest) / ((TIN + TOUT) / 1_000_000)) if cheapest else 0

TOP = 12
trs = ''.join(
    f"<tr><td>{html.escape(r['name'][:40])}</td><td class=n><b>{r['n']}</b></td>"
    f"<td class=n>{r['swing']:,.0f}%</td><td>{r['last'][5:]}</td></tr>"
    for r in rows[:TOP])

ref_in = ref_blend

page = f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<title>What a credit costs — decoding AI credit pricing</title>
<meta name=viewport content="width=device-width,initial-scale=1">
<meta name=description content="Turn a credit into $/1M tokens, and see how often the model behind a credit line repriced: {repriced} models moved in the last 30 days, {three_plus} of them three times or more.">
<style>
:root{{--ink:#12100e;--mut:#6d665f;--line:#e6e0d7;--bg:#fbf9f6;--acc:#8a2b18}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,sans-serif}}
.w{{max-width:740px;margin:0 auto;padding:34px 22px 60px}}
h1{{font-size:29px;line-height:1.14;letter-spacing:-.02em;margin:0 0 10px}}
.lede{{color:var(--mut);margin:0 0 26px;max-width:62ch}}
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
.box{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px;margin-top:10px}}
label{{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.1em;color:var(--mut);margin-bottom:4px}}
input{{width:100%;box-sizing:border-box;font:15px -apple-system,sans-serif;padding:9px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink)}}
.g2{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
.out{{margin-top:14px;padding-top:12px;border-top:1px solid var(--line);font-size:14px}}
.big{{font-size:26px;font-weight:600;letter-spacing:-.02em}}
.cta{{background:var(--ink);color:#fff;border-radius:10px;padding:20px 22px;margin-top:30px}}
.cta a{{color:#fff}}
.cta h3{{margin:0 0 6px;font-size:17px}}
footer{{margin-top:34px;font-size:11.5px;color:var(--mut);border-top:1px solid var(--line);padding-top:12px}}
a{{color:var(--acc)}}
</style></head><body><div class=w>
<p class=small><a href="/">AI Price Watch</a> — credit decoder</p>
<h1>Your customer buys credits. The catalogue price behind them moved {rows[0]['n'] if rows else 0} times last month.</h1>
<p class=lede>A credit hides two numbers: how many tokens it buys, and what those tokens cost the day the credit
was sold. The second number moves. In the last 30 days, {repriced} models in the open catalogue changed price,
{three_plus} of them three times or more — median {median_moves} moves each. Nothing on a customer's bill shows it.
These are the prices the catalogue published on each date; a move can be a vendor decision or a correction to the
listing, and the log records both.</p>

<div class=k>
 <div class=c><div class=l>Repriced, 30 days</div><div class=v>{repriced}</div><div class=s>models in the catalogue</div></div>
 <div class=c><div class=l>Three or more moves</div><div class=v>{three_plus}</div><div class=s>fastest: {rows[0]['n'] if rows else 0} moves</div></div>
 <div class=c><div class=l>Cheapest capable, blended</div><div class=v>${ref_in:.4g}</div><div class=s>per 1M tokens, 120M in / 18M out</div></div>
</div>

<h2>Decode a credit</h2>
<div class=box>
 <div class=g2>
  <div><label>Price per credit (USD)</label><input id=pc type=number step=0.0001 value=0.02></div>
  <div><label>Tokens per credit</label><input id=tc type=number step=100 value=5000></div>
 </div>
 <div class=out>
  Effective rate: <span class=big id=eff>$4.00</span> per 1M tokens<br>
  <span class=small id=cmp></span>
 </div>
</div>

<h2>Fastest-repricing models, last 30 days</h2>
<table><tr><th>Model</th><th class=n>Price moves</th><th class=n>Largest swing</th><th>Last move</th></tr>
{trs}</table>
<p class=small>Cuts and rises both count. <b>Latest</b> aliases are excluded from this table: they re-point by
design when a new model ships, so their move counts are routing, not repricing ({len(alias_rows)} such aliases moved
inside the window). A credit pack priced off any model above needs a re-price clause or a buffer, and the buffer
needs to be a number, not a margin someone remembers.</p>

<h2>What this is for</h2>
<p class=small>If you sell AI as credits, seats or prepaid packs, the cost side of your product is a moving
target and your price list is not. This page decodes one credit and names the models that move most; the full
change log, per model and per day, is at <a href="/api/">/api/</a> and <a href="/cost-index/">/cost-index/</a>.</p>

<div class=cta>
<h3>One page: your credit line, marked to market</h3>
<p style="margin:0 0 10px;font-size:14px;opacity:.9">Send one credit definition and the model behind it. I return a
one-page read: the effective $/1M today, every repricing in the last 30 days, the margin at each price, and the
words for a re-price clause that a customer will accept. Free as a format sample, yours to keep.</p>
<a href="mailto:sambombayoffice@gmail.com?subject=Credit%20line%20marked%20to%20market">sambombayoffice@gmail.com</a>
</div>

<footer>Generated {TODAY} from the OpenRouter public catalogue — {len(LAT['models'])} models quoted, {len(CH):,}
dated price events since {min(c['date'] for c in CH)}. Window for the table: {CUT} to {TODAY}. Prices USD per
million tokens; a credit's own terms are yours, not ours. Built by Noir &amp; Co.</footer>
</div>
<script>
const pc=document.getElementById('pc'),tc=document.getElementById('tc'),
      eff=document.getElementById('eff'),cmp=document.getElementById('cmp');
function calc(){{
  const p=parseFloat(pc.value)||0, t=parseFloat(tc.value)||0;
  if(!t){{eff.textContent='—';cmp.textContent='';return;}}
  const rate=p/t*1e6;
  eff.textContent='$'+rate.toFixed(rate<1?3:2);
  const ref={ref_in};
  const rel=ref? (rate/ref):0;
  cmp.textContent=ref? ('Today the cheapest capable model bills at $'+ref.toFixed(4)+' per 1M tokens blended (120M in / 18M out) — this credit is '+(rel>=1?rel.toFixed(1)+'x that':'below it')+'.') : '';
}}
pc.addEventListener('input',calc); tc.addEventListener('input',calc); calc();
</script>
</body></html>"""

out = os.path.join(ROOT, 'credits')
os.makedirs(out, exist_ok=True)
open(os.path.join(out, 'index.html'), 'w').write(page)
json.dump({'generated': TODAY, 'window': [CUT, TODAY], 'models_repriced': repriced,
           'three_plus': three_plus, 'median_moves': median_moves,
           'cheapest_blended_per_m': round(ref_in,6), 'cheapest_name': cheapest['name'] if cheapest else None, 'fastest': rows[:TOP]},
          open(os.path.join(out, 'summary.json'), 'w'), indent=1)
print('models repriced', repriced, 'three_plus', three_plus, 'median', median_moves,
      'cheapest in', ref_in, 'fastest', rows[0]['name'], rows[0]['n'])
print('wrote', os.path.join(out, 'index.html'))
