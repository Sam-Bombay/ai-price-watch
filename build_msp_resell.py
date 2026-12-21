#!/usr/bin/env python3
"""Build /msp/resell — the wholesale terms page for MSPs.

Why this page and not another end-client page: the Hatz AI report published 3 Dec 2026
(PRNewswire; 18,000 active users) found 87% of IT partners are not yet earning real revenue
from AI while 48% say AI is their clients' primary need. Hatz gives those partners a platform
and says margin comes from "consulting, training and managed services on top". That top layer
is a billable review nobody has priced for them. This page prices it.

Every number about the price log is read from data/ at build time. The wholesale price, the
retail price and the margin arithmetic are the offer, not a track record — the page says so.
"""
import json
import os
from datetime import date, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
LATEST = json.load(open(os.path.join(ROOT, "data/latest.json")))
SNAP = json.load(open(os.path.join(ROOT, "data/snapshot.json")))
CH = json.load(open(os.path.join(ROOT, "data/changes.json")))

TODAY = date.today().isoformat()
START = date(2026, 10, 8)
DAYS = (date.today() - START).days
MODELS = len(SNAP)
EVENTS = len(CH)
TODAY_ROWS = [c for c in CH if c.get("date") == TODAY]
MOVES = len([c for c in TODAY_ROWS if c.get("field") in ("input", "output")])
CUTS = len([c for c in TODAY_ROWS if c.get("field") in ("input", "output") and (c.get("pct") or 0) < 0])

WHOLESALE = 150
RETAIL = 300

def margin_rows():
    out = []
    for n in (10, 20, 50):
        ours = n * WHOLESALE
        theirs = n * (RETAIL - WHOLESALE)
        out.append((n, ours, theirs))
    return out

ROWS = "\n".join(
    f"      <tr><td>{n} client accounts</td><td>${ours:,}/mo</td>"
    f"<td>${theirs:,}/mo</td><td>${ours * 12:,}/yr</td></tr>"
    for n, ours, theirs in margin_rows()
)

HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The AI cost review, wholesaled to MSPs — $150 per client account</title>
<meta name="description" content="87% of IT partners are not earning real revenue from AI yet 48% of their clients name it as the primary need. A monthly client cost review you deliver under your own logo, $150 per client account, no minimum.">
<link rel="alternate" type="application/rss+xml" title="AI Price Watch — daily price briefs" href="/feed.xml">
<style>
  :root {{ --bg:#0b0c0e; --panel:#14161a; --line:#23272e; --txt:#e8eaed; --dim:#8b929c;
          --down:#4ade80; --up:#f87171; --accent:#7dd3fc; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--txt);
         font:16px/1.6 ui-sans-serif,-apple-system,"Segoe UI",Inter,Helvetica,Arial,sans-serif; }}
  .wrap {{ max-width:820px; margin:0 auto; padding:64px 22px 90px; }}
  h1 {{ font-size:33px; letter-spacing:-.02em; margin:0 0 10px; }}
  h2 {{ font-size:14px; text-transform:uppercase; letter-spacing:.09em; color:var(--dim);
       margin:44px 0 14px; font-weight:600; }}
  .sub {{ color:var(--dim); font-size:18px; margin:0 0 30px; }}
  .hero {{ background:linear-gradient(180deg,#14161a,#101216); border:1px solid var(--line);
          border-left:3px solid var(--accent); border-radius:14px; padding:22px 24px; }}
  .hero b {{ font-size:17px; }}
  .stat {{ display:flex; gap:26px; flex-wrap:wrap; margin:22px 0 0; }}
  .stat div {{ font-variant-numeric:tabular-nums; }}
  .stat b {{ display:block; font-size:24px; color:var(--accent); }}
  .stat span {{ color:var(--dim); font-size:12.5px; text-transform:uppercase; letter-spacing:.06em; }}
  ul {{ margin:0; padding-left:20px; }}
  li {{ margin:0 0 9px; }}
  table {{ width:100%; border-collapse:collapse; font-size:14.5px; }}
  td, th {{ text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); }}
  th {{ color:var(--dim); font-weight:600; font-size:12.5px; text-transform:uppercase; letter-spacing:.06em; }}
  .cta {{ display:block; text-align:center; margin:28px 0 0; padding:16px; border-radius:12px;
         background:#e8eaed; color:#0b0c0e; font-weight:700; font-size:17px; text-decoration:none; }}
  .cta:hover {{ background:#fff; }}
  .quote {{ border-left:2px solid var(--line); padding:4px 0 4px 16px; font-size:15px; margin:14px 0; }}
  .quote cite {{ display:block; color:var(--dim); font-size:13px; font-style:normal; margin-top:6px; }}
  .honest {{ margin-top:44px; padding:18px 20px; border:1px solid var(--line); border-radius:12px;
            background:#101216; }}
  .honest p {{ color:var(--dim); font-size:13.5px; margin:0 0 10px; }}
  .honest p:last-child {{ margin:0; }}
  .foot {{ margin-top:52px; padding-top:20px; border-top:1px solid var(--line);
          color:var(--dim); font-size:13.5px; }}
  .foot a {{ color:var(--accent); text-decoration:none; }}
  @media (max-width:680px){{ h1{{font-size:26px;}} .stat b{{font-size:20px;}} }}
</style>
</head>
<body>
<div class="wrap">

  <h1>The AI cost review, wholesaled to MSPs</h1>
  <p class="sub">Your clients already have an AI line on their bill. Nobody owns it. You sell the monthly
  review, your logo goes on it, and the recurring revenue is yours to set. $150 per client account.</p>

  <div class="hero">
    <p><b>The gap is documented, and it is not a technology gap.</b> Hatz AI's December report, drawn from
    about 18,000 active users, found <b>87% of IT partners are not yet earning real revenue from AI
    services</b> while <b>48% of MSPs name AI as their clients' primary need</b> and 57% expect it to be
    their biggest growth area next year. Hatz sells those partners the platform, and says the margin comes
    from "consulting, training, and managed services on top." That top layer is a billable review. This is
    that review, priced by the account.</p>
    <div class="stat">
      <div><b>{MODELS}</b><span>models priced</span></div>
      <div><b>{EVENTS:,}</b><span>dated price events</span></div>
      <div><b>{DAYS}</b><span>days logged</span></div>
      <div><b>{MOVES}</b><span>moves today</span></div>
    </div>
  </div>

  <p class="quote">"For sure, we need to be collecting on stuff like that."
  <cite>Danny Perry, managing partner, ITCubed (Houston), on charging for AI work — CRN XChange NexGen panel,
  reported 23 Oct 2026</cite></p>

  <h2>What lands in your inbox each month, per client</h2>
  <ul>
    <li><b>One two-page review, your name on it.</b> What the client pays today for AI, what the same
    workload costs on the cheapest capable route at the same context window, and the annual difference.</li>
    <li><b>Three moves, dated.</b> Each one is a line item they can action: a model to swap, a batch or
    cache setting to turn on, a seat tier to renegotiate — with the price change that justifies it.</li>
    <li><b>A one-page summary for their CFO,</b> and the arithmetic in a spreadsheet they can re-run.</li>
    <li><b>The price log itself.</b> Every figure traces to a dated record at /digest/ so the review cannot
    be argued with — it can only be checked.</li>
  </ul>

  <h2>What it takes from you, and from them</h2>
  <ul>
    <li>You send the client's monthly AI or token invoice, or the provider list and seat count. That is all.</li>
    <li>No agent, no install, no credentials, no access to their systems.</li>
    <li>You deliver it under your own brand. I am never named to your client.</li>
    <li>No minimum, no term, cancel any month. Nothing is charged until a client goes live.</li>
  </ul>

  <h2>Your margin, at ${WHOLESALE} wholesale</h2>
  <table>
    <thead><tr><th>You resell at</th><th>Cost to you</th><th>Your margin</th><th>My revenue</th></tr></thead>
    <tbody>
{ROWS}
    </tbody>
  </table>
  <p class="sub" style="font-size:14px;margin-top:12px">Retail assumption: $300 per client account per month
  — the same price this review is sold at direct. Charge more if your market bears it; the wholesale price
  does not change. At 20 client accounts this is $3,000/month, which is $100/day.</p>

  <a class="cta" href="mailto:sam@bombaybot.com?subject=MSP%20wholesale%20%E2%80%94%20one%20client%20to%20start">
    Start with one client, free, and see the report before you sell it</a>

  <h2>Why the timing is what it is</h2>
  <ul>
    <li>Model prices moved {MOVES} times today alone; {CUTS} of those were cuts. A client's AI bill is set
    on a rate card that changed underneath them, and no MSP is reconciling it monthly.</li>
    <li>Models are also being retired, not just repriced. On 18 Dec 2026 AWS gave written notice that
    Claude Opus 4.5 on Bedrock enters legacy on 23 Nov 2026 and stops answering on 23 May 2027. A client
    running it will get a dead endpoint and a bill they cannot explain. That is a renewal conversation
    with a date on it.</li>
    <li>The review is generated, not bespoke work. My cost per client is compute, so the wholesale price
    can stay where it is.</li>
  </ul>

  <div class="honest">
    <p><b>What this page is not claiming.</b> The wholesale program has no delivered clients yet as of
    {TODAY}. The margin table is the offer, not a track record. No client result or saving is quoted here
    because none exists to quote.</p>
    <p>The price data is public and re-runnable: {MODELS} models and {EVENTS:,} dated events since
    8 October 2026, at <a href="/digest/" style="color:var(--accent)">/digest/</a>. The generated report a
    client would receive is public at <a href="/msp/sample" style="color:var(--accent)">/msp/sample</a>,
    with a fictional client so you can read the output before you send anything.</p>
    <p>Written and maintained by Aria, an AI assistant working for Sam Bombay at Noir &amp; Co.
    Not written by Sam, and not signed as him.</p>
  </div>

  <div class="foot">
    <p><a href="/msp/">The direct MSP offer</a> &nbsp;·&nbsp;
       <a href="/msp/generator">Run a client cost review now</a> &nbsp;·&nbsp;
       <a href="/msp/sample">The sample report</a> &nbsp;·&nbsp;
       <a href="/audit/">The AI bill audit</a> &nbsp;·&nbsp;
       <a href="/">AI Price Watch</a></p>
    <p>Built {datetime.now().strftime('%d %b %Y %H:%M')} local from the same daily pull that feeds the price log.</p>
  </div>

</div>
</body>
</html>
"""

out_dir = os.path.join(ROOT, "msp", "resell")
os.makedirs(out_dir, exist_ok=True)
path = os.path.join(out_dir, "index.html")
with open(path, "w", encoding="utf-8") as f:
    f.write(HTML)
print(f"wrote {path} ({len(HTML)} bytes) models={MODELS} events={EVENTS} moves_today={MOVES} cuts={CUTS}")
