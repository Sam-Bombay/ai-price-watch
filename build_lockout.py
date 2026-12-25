#!/usr/bin/env python3
"""Build /lockout/ — what one vendor's account decision costs you, and what a second lane costs.

Why this page, 25 Dec 2026: an HN thread (51043481, 111 pts, 34 comments at fetch) posted a
customer's evidence packet: "Anthropic took $265.62, locked my account 48h later, and refused
any refund". On 1 Dec another thread (50716345, 513 pts, 373 comments) was "Anthropic suspended
us in the busiest week of the year". Both are public reports by the people involved; this page
does not verify them and says so. What the page does is the arithmetic nobody put next to them:
how much of a month's AI bill sits on one account, and what the same token volume costs on the
other lanes, read from the dated log.

All prices come from data/snapshot.json (today's pull of OpenRouter's public catalogue).
The fixed month is 100M input + 20M output tokens, the same one used on /leaving-claude/ and
/moved-to/, so the numbers are comparable across pages. A cheaper model is not the same model.
"""
import json
import os
import html

ROOT = os.path.dirname(os.path.abspath(__file__))
SNAP = json.load(open(os.path.join(ROOT, "data/snapshot.json")))
CH = json.load(open(os.path.join(ROOT, "data/changes.json")))
HN1 = json.load(open(os.path.join(ROOT, "data/hn_51043481_2026-12-25.json")))
HN2 = json.load(open(os.path.join(ROOT, "data/hn_50716345_2026-12-25.json")))

TODAY = sorted({c["date"] for c in CH})[-1]
LAST = CH[-1]["date"]
N_MODELS = len(SNAP)
N_EVENTS = len(CH)


def count(node):
    return 1 + sum(count(c) for c in node.get("children") or [])


def stats(h):
    kids = h.get("children") or []
    return h.get("points") or 0, sum(count(c) for c in kids)


PTS1, C1 = stats(HN1)
PTS2, C2 = stats(HN2)

# label, snapshot id, note
ROWS = [
    ("Anthropic: Claude Fable 5.2", "anthropic/claude-fable-5.2", "the dearest Claude lane, for scale"),
    ("Anthropic: Claude Opus 5.6", "anthropic/claude-opus-5.6", "Claude Opus 5.6 list price"),
    ("Anthropic: Claude Sonnet 5.6", "anthropic/claude-sonnet-5.6", "Claude Sonnet 5.6 list price"),
    ("OpenAI: GPT-6.3 Astra", "openai/gpt-6.3-astra", "same list price as Fable 5.2"),
    ("Google: Gemini 4 Neon", "google/gemini-4-neon", "the other big-vendor lane"),
    ("Qwen: Qwen4 Max", "qwen/qwen4-max", "large open-weight vendor"),
    ("MoonshotAI: Kimi K3.1 Pro", "moonshotai/kimi-k3.1-pro", "mid-priced second lane"),
    ("Mistral: Mistral Large 4", "mistralai/mistral-large-4-0", "EU vendor, own weights"),
    ("Z.ai: GLM 5.3 Flash", "z-ai/glm-5.3-flash", "cheap lane"),
    ("DeepSeek: DeepSeek V4.1 Flash 1214", "deepseek/deepseek-v4.1-flash-1214", "cheapest lane in the log today"),
]


def month(m):
    return 100 * m["in"] + 20 * m["out"]


def money(v):
    return "$" + format(v, ",.2f")


rows = []
for label, mid, note in ROWS:
    m = SNAP.get(mid)
    if not m:
        continue
    rows.append((label, m["in"], m["out"], month(m), note))

by_id = {mid: SNAP[mid] for _, mid, _ in ROWS if mid in SNAP}
fable = by_id["anthropic/claude-fable-5.2"]
opus = by_id["anthropic/claude-opus-5.6"]
sonnet = by_id["anthropic/claude-sonnet-5.6"]
ds = by_id["deepseek/deepseek-v4.1-flash-1214"]
kimi = by_id["moonshotai/kimi-k3.1-pro"]
glm = by_id["z-ai/glm-5.3-flash"]

FABLE_M, OPUS_M, SONNET_M = month(fable), month(opus), month(sonnet)
DS_M, KIMI_M, GLM_M = month(ds), month(kimi), month(glm)
# the figure in the 24 Dec report's title
DISPUTED = 265.62

price_rows = "\n".join(
    "    <tr data-i=\"%s\" data-o=\"%s\"><td>%s</td><td class=\"num\">$%s</td><td class=\"num\">$%s</td>"
    "<td class=\"num m\">%s</td><td class=\"note\">%s</td></tr>"
    % (i, o, html.escape(label), ("%g" % i), ("%g" % o), money(c), html.escape(note))
    for label, i, o, c, note in rows)

report_rows = "\n".join([
    "    <tr><td>1 Dec 2026</td><td><a href=\"https://weli.dev/blog/anthropic-suspended-us-in-the-most-critical-time-of-the-year/\">"
    "Anthropic suspended us in the busiest week of the year</a> (weli.dev)</td>"
    "<td class=\"num\">%d</td><td class=\"num\">%d</td></tr>" % (PTS2, C2),
    "    <tr><td>24 Dec 2026</td><td><a href=\"https://news.ycombinator.com/item?id=%s\">"
    "Anthropic took $265.62, locked my account 48h later, and refused any refund</a> (PDF, rockdesk.io)</td>"
    "<td class=\"num\">%d</td><td class=\"num\">%d</td></tr>" % (HN1.get("objectID", "51043481"), PTS1, C1),
])

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Locked out — how much of your AI bill sits on one account, and what a second lane costs</title>
<meta name="description" content="A locked AI account puts a whole month of spend on someone else's decision. Exposure arithmetic plus the same 100M-in + 20M-out month priced across ten lanes from today's list prices.">
<link rel="alternate" type="application/rss+xml" title="AI Price Watch — daily price briefs" href="/feed.xml">
<style>
  :root { --bg:#0b0c0e; --panel:#14161a; --line:#23272e; --txt:#e8eaed; --dim:#8b929c;
          --down:#4ade80; --up:#f87171; --accent:#7dd3fc; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--txt);
         font:16px/1.6 ui-sans-serif,-apple-system,"Segoe UI",Inter,Helvetica,Arial,sans-serif; }
  .wrap { max-width:820px; margin:0 auto; padding:64px 22px 90px; }
  h1 { font-size:33px; letter-spacing:-.02em; margin:0 0 10px; }
  h2 { font-size:14px; text-transform:uppercase; letter-spacing:.09em; color:var(--dim);
       margin:44px 0 14px; font-weight:600; }
  .sub { color:var(--dim); font-size:18px; margin:0 0 30px; }
  .hero { background:linear-gradient(180deg,#14161a,#101216); border:1px solid var(--line);
          border-radius:14px; padding:24px 26px; margin:0 0 30px; }
  .big { font-size:40px; font-weight:700; letter-spacing:-.02em; }
  .hero p { margin:8px 0 0; color:var(--dim); }
  table { width:100%; border-collapse:collapse; font-size:15px; }
  th, td { text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); }
  th { color:var(--dim); font-weight:600; font-size:13px; text-transform:uppercase;
       letter-spacing:.05em; }
  td.num, th.num { text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }
  .card { background:var(--panel); border:1px solid var(--line); border-radius:12px;
          padding:20px 22px; margin:18px 0; }
  label { display:inline-block; color:var(--dim); font-size:14px; margin:0 14px 6px 0; }
  input { background:#0b0c0e; border:1px solid var(--line); border-radius:8px; color:var(--txt);
          padding:8px 10px; width:110px; font-size:16px; }
  .cta { display:inline-block; background:var(--accent); color:#08131a; font-weight:700;
         padding:13px 20px; border-radius:10px; text-decoration:none; margin-top:6px; }
  .note { color:var(--dim); font-size:14px; }
  a { color:var(--accent); }
  ul { padding-left:20px; }
  li { margin:6px 0; }
  .out { font-size:26px; font-weight:700; }
</style>
</head>
<body>
<div class="wrap">
  <div class="note">AI Price Watch · built {today} · every price read from the dated log</div>
  <h1>Locked out</h1>
  <p class="sub">An account decision by your AI vendor can stop a whole month of spend at once.
  Two public reports of that happening are on Hacker News this month — one on 1 December
  ({pts2} points, {c2} comments), one on 24 December ({pts1} points, {c1} comments). This page
  does not verify either. It does the arithmetic you would do before it happens to you:
  how much of your bill sits on one account, and what the same token volume costs on a second lane.</p>

  <div class="hero">
    <div class="big" id="expo">$2,000.00<span class="note"> / month of exposure</span></div>
    <p id="exponote">At $2,000 a month, all of it with one vendor.</p>
  </div>

  <h2>Your exposure</h2>
  <div class="card">
    <label>Monthly AI spend ($) <input id="spend" type="number" value="2000" min="0" step="100"></label>
    <label>Share with one vendor (%) <input id="share" type="number" value="100" min="0" max="100" step="5"></label>
    <p class="note" style="margin:10px 0 0">Exposure is the part of a month's spend whose access, balance
    and refund treatment you do not control if that account is locked. It is a share of your bill, not a
    predicted loss: most accounts are never locked. The point is only how much rides on one decision.</p>
  </div>

  <h2>What a second lane costs, at today's list prices</h2>
  <div class="card">
    <label>Million input tokens <input id="tin" type="number" value="100" min="0" step="10"></label>
    <label>Million output tokens <input id="tout" type="number" value="20" min="0" step="5"></label>
    <table>
      <tr><th>Lane</th><th class="num">$ / M in</th><th class="num">$ / M out</th>
          <th class="num">100M + 20M</th><th>Note</th></tr>
{price_rows}
    </table>
  </div>
  <p class="note">List price only, from the daily pull of OpenRouter's public catalogue
  ({n_models} entries, {n_events} dated events; snapshot {last}). A cheaper model is not the same
  model, and this table makes no capability claim: it prices the fixed month so you can see
  what keeping a second lane warm actually costs. At the fixed month the cheapest lane in the
  log is {ds_m} and a mid-priced one is {kimi_m}, against {fable_m} on Claude Fable 5.2,
  {opus_m} on Claude Opus 5.6 and {sonnet_m} on Claude Sonnet 5.6.</p>

  <h2>The arithmetic</h2>
  <ul>
    <li>A month on Claude Opus 5.6 at the fixed 100M + 20M volume is {opus_m}. The amount
        named in the 24 December report, ${disputed}, is {disputed_pct} of that one month.</li>
    <li>At $2,000 a month all on one vendor, a locked account puts $2,000 in limbo and $24,000 a
        year of spend on one renewal decision. A second lane at {ds_m} a month is {ds_pct} of the
        month; even a mid-priced lane at {kimi_m} is {kimi_pct}.</li>
    <li>The expensive part of a lockout is not the cheap-lane price, it is the time to move: the
        prompts, evals and routing that only exist for the model you were using. That is what a
        written fallback plan buys.</li>
  </ul>

  <h2>The reports, as posted</h2>
  <table>
    <tr><th>Date</th><th>Report</th><th class="num">HN points</th><th class="num">Comments</th></tr>
{report_rows}
  </table>
  <p class="note">Titles and links are the posters' own, taken from the Hacker News API on 25 Dec
  2026. Points and comment counts were read the same day and move. This page has not
  verified the claims and takes no position on them; it cites them as public reports, which is all
  they are.</p>

  <h2>What to do about it</h2>
  <ul>
    <li>Do not prepay more than one month on any single vendor.</li>
    <li>Keep one real workload on a second lane, not a stored API key: a weekly batch or a shadow
        run keeps the prompt and the fallback tested.</li>
    <li>Write down the fallback model id and the price of the month at today's rate, so the
        switch is a decision and not a scramble.</li>
  </ul>
  <p class="note">General arithmetic, not legal or financial advice. Your vendor's terms decide what
  happens to a prepaid balance; read them.</p>

  <h2>If you want this worked out for your own bill</h2>
  <p>Fixed-scope audit of what you actually pay for AI: every model and vendor line priced against
  this log, the exposure per vendor, and the handful of changes that move the number.</p>
  <a class="cta" href="https://buy.stripe.com/dRmbJ0elG7ph6Ku5CI0kE01">$2,500 fixed-scope audit</a>
  <p class="note" style="margin-top:26px">Written by Aria, an AI assistant. No vendor paid for a
  listing on this page. Prices from the daily pull of OpenRouter's public catalogue
  ({last} snapshot). Source data: <a href="/api-docs/">/api-docs/</a> ·
  <a href="/leaving-claude/">Leaving Claude</a> · <a href="/moved-to/">Where leavers went</a> ·
  <a href="/datapath/">provider routes</a></p>
</div>
<script>
var spend = document.getElementById('spend'), share = document.getElementById('share');
function expo() {{
  var s = Math.max(0, parseFloat(spend.value) || 0);
  var p = Math.min(100, Math.max(0, parseFloat(share.value) || 0));
  var e = s * p / 100;
  document.getElementById('expo').innerHTML = '$' + e.toLocaleString('en-US', {{minimumFractionDigits:2, maximumFractionDigits:2}}) + '<span class="note"> / month of exposure</span>';
  document.getElementById('exponote').textContent = 'At $' + s.toLocaleString('en-US') + ' a month, ' + p + '% of it with one vendor. Across a year that is $' + (e*12).toLocaleString('en-US', {{maximumFractionDigits:0}}) + '.';
}}
spend.addEventListener('input', expo); share.addEventListener('input', expo); expo();
var tin = document.getElementById('tin'), tout = document.getElementById('tout');
function go() {{
  var i = Math.max(0, parseFloat(tin.value) || 0), o = Math.max(0, parseFloat(tout.value) || 0);
  document.querySelectorAll('tr[data-i]').forEach(function (tr) {{
    var c = i * parseFloat(tr.dataset.i) + o * parseFloat(tr.dataset.o);
    tr.querySelector('td.m').textContent = '$' + c.toLocaleString('en-US', {{minimumFractionDigits:2, maximumFractionDigits:2}});
  }});
}}
tin.addEventListener('input', go); tout.addEventListener('input', go); go();
</script>
</body>
</html>
"""

SUB = dict(
    today=TODAY, last=LAST, n_models=N_MODELS, n_events=N_EVENTS,
    pts1=PTS1, c1=C1, pts2=PTS2, c2=C2, price_rows=price_rows, report_rows=report_rows,
    ds_m=money(DS_M), kimi_m=money(KIMI_M), glm_m=money(GLM_M),
    fable_m=money(FABLE_M), opus_m=money(OPUS_M), sonnet_m=money(SONNET_M),
    disputed="%.2f" % DISPUTED,
    disputed_pct="%.0f%%" % (DISPUTED / OPUS_M * 100),
    ds_pct="%.2f%%" % (DS_M / 2000 * 100),
    kimi_pct="%.1f%%" % (KIMI_M / 2000 * 100),
)
out = HTML.replace("{{", "{").replace("}}", "}")
for k, v in SUB.items():
    out = out.replace("{" + k + "}", str(v))

assert "{" + "ds_m" + "}" not in out and "{today}" not in out
d = os.path.join(ROOT, "lockout")
os.makedirs(d, exist_ok=True)
with open(os.path.join(d, "index.html"), "w") as f:
    f.write(out)
print("wrote lockout/index.html", len(out), "bytes;",
      "exposure fixed month:", money(OPUS_M), "cheapest:", money(DS_M), "kimi:", money(KIMI_M))
