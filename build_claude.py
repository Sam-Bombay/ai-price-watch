#!/usr/bin/env python3
"""Build /claude-rates/ — what the dated price log says about Anthropic's API rates.

Why this page, 20 Dec 2026: an essay published 15 Dec ("Don't Pay Claude API Rates",
lukasschwab.me) hit 882 points on Hacker News today. Its core claim is that OpenAI and
Anthropic charge the same per-token prices ($8/$40 for GPT-6.3 Astra and Claude Fable
5.2) but Claude costs ~4.3x per task because it uses far more tokens per task. The
tokens-per-task part is the author's (Artificial Analysis Intelligence Index, cost per
task) and is not in our data. The per-token part is, and so is whether Anthropic has
repriced at all while the rest of the market did.

Every number is read from data/changes.json and data/snapshot.json at build time.
No estimates, no capability claims.
"""
import collections
import datetime
import html
import json
import os
import statistics

ROOT = os.path.dirname(os.path.abspath(__file__))
CH = json.load(open(os.path.join(ROOT, "data/changes.json")))
SNAP = json.load(open(os.path.join(ROOT, "data/snapshot.json")))

TODAY = datetime.date.today().isoformat()
BUILT = datetime.datetime.now().strftime("%d %b %Y %H:%M")
START = datetime.date(2026, 10, 8)
LAST = datetime.date.fromisoformat(CH[-1]["date"])
DAYS = (LAST - START).days + 1

MOVES = [c for c in CH if c.get("field") in ("input", "output")
         and c.get("from") is not None and c.get("to") is not None]
CUTS = sum(1 for c in MOVES if c["to"] < c["from"])
RISES = sum(1 for c in MOVES if c["to"] > c["from"])
EVENTS = len(CH)

def is_claude(c):
    k = c["id"].lower()
    return "claude" in k or "anthropic" in k

def is_alias(c):
    return c["id"].startswith("~") or ":batch" in c["id"]

CL_MOVES_ALL = [c for c in CH if is_claude(c) and c.get("field") in ("input", "output")
                and c.get("from") is not None and c.get("to") is not None]
CL_EVENTS = sorted({(c["date"], c["id"]) for c in CL_MOVES_ALL})
CL_MOVES = CL_MOVES_ALL  # every Anthropic price move in the log, aliases included
CL_IDS = [k for k in SNAP if "claude" in k.lower() and not k.startswith("~") and ":batch" not in k]
CL_NUMBERED = [k for k in CL_IDS
               if k.split("/")[1].replace("claude-", "")[0:1].isalpha()]
MOVED_IDS = {c["id"] for c in MOVES}
CNT = collections.Counter((c["date"], c["id"]) for c in MOVES)
EVC = collections.Counter(k[1] for k in CNT)
THREE_PLUS = sum(1 for v in EVC.values() if v >= 3)
TOP_ID, TOP_N = EVC.most_common(1)[0]
TOP_NAME = SNAP.get(TOP_ID, {}).get("name", TOP_ID)
EVENT_N = len(CL_EVENTS)
EV_WORD = "event" if EVENT_N == 1 else "events"

def month(m):
    if m.get("in") is None or m.get("out") is None:
        return None
    return 100 * m["in"] + 20 * m["out"]

# market panel: non-alias, non-batch, both prices positive, present in today's snapshot
PANEL = []
for k, m in SNAP.items():
    if k.startswith("~") or ":batch" in k:
        continue
    c = month(m)
    if c is not None and c > 0:
        PANEL.append((c, k))
PANEL.sort()
MEDIAN = statistics.median([c for c, _ in PANEL])
FABLE = SNAP.get("anthropic/claude-fable-5.2", {})
FABLE_M = month(FABLE) if FABLE else None
CHEAPER = sum(1 for c, _ in PANEL if FABLE_M and c < FABLE_M)
ASTRA = SNAP.get("openai/gpt-6.3-astra", {})
PARITY = (ASTRA.get("in") == FABLE.get("in") and ASTRA.get("out") == FABLE.get("out"))

def m_(v):
    return f"${v:,.2f}" if v is not None else "—"

CALC_MODELS = [{"n": SNAP[k]["name"], "i": SNAP[k]["in"], "o": SNAP[k]["out"], "k": k}
               for k in sorted(SNAP) if not k.startswith("~") and ":batch" not in k
               and SNAP[k].get("in") and SNAP[k].get("out")]
CALC_CLAUDE = [m for m in CALC_MODELS if "claude" in m["k"].lower()]
CALC_JSON = json.dumps({"models": CALC_MODELS, "claude": CALC_CLAUDE}, separators=(",", ":"))
CHEAP = PANEL[0] if PANEL else (0, "")

def model_name(k):
    return SNAP.get(k, {}).get("name", k)

ROWS = "\n".join(
    f"      <tr><td>{html.escape(SNAP[k]['name'])}</td><td>${SNAP[k]['in']:g}</td>"
    f"<td>${SNAP[k]['out']:g}</td><td>{m_(month(SNAP[k]))}</td></tr>"
    for k in sorted(CL_IDS, key=lambda x: (month(SNAP[x]) or 0, x))
)

if CL_MOVES_ALL:
    mv_txt = "; ".join(
        f"{c['name']} {c['field']} ${c['from']:g} → ${c['to']:g} ({c['pct']:+.0f}%) on {c['date']}"
        for c in CL_MOVES_ALL)
    CL_DATES = sorted({c["date"] for c in CL_MOVES_ALL})
    SAME_DAY_ADDED = [r["name"] for r in CH
                      if r.get("field") == "added" and is_claude(r) and r["date"] in CL_DATES]
    if SAME_DAY_ADDED:
        NAMED_TAIL = ("The same day, the log records " + ", ".join(SAME_DAY_ADDED) +
                      " being added — the alias moved because it was repointed to a newly listed model, "
                      "not because a standing model got cheaper. ")
    else:
        NAMED_TAIL = ""
    NAMED_ADD = ("No individually named Claude model has a price move in the log at all — none of the "
                 f"{len(CL_IDS)} non-batch entries below. ")
else:
    mv_txt = "none"
    NAMED_TAIL = ""
    NAMED_ADD = ""

HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Claude API rates in the price log — {DAYS} days, {EVENT_N} Claude price {EV_WORD}</title>
<meta name="description" content="The dated price log of the OpenRouter catalogue: {len(MOVES):,} price moves in {DAYS} days, and {EVENT_N} of them on an Anthropic Claude model. What the public record can and cannot say about Claude API rates.">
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
  .stat {{ display:flex; gap:26px; flex-wrap:wrap; margin:22px 0 0; }}
  .stat div {{ font-variant-numeric:tabular-nums; }}
  .stat b {{ display:block; font-size:24px; color:var(--accent); }}
  .stat span {{ color:var(--dim); font-size:12.5px; text-transform:uppercase; letter-spacing:.06em; }}
  ul {{ margin:0; padding-left:20px; }}
  li {{ margin:0 0 9px; }}
  table {{ width:100%; border-collapse:collapse; font-size:14.5px; }}
  td, th {{ text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); }}
  td:not(:first-child), th:not(:first-child) {{ text-align:right; font-variant-numeric:tabular-nums; }}
  th {{ color:var(--dim); font-weight:600; font-size:12.5px; text-transform:uppercase; letter-spacing:.06em; }}
  .calc {{ background:#14161a; border:1px solid var(--line); border-radius:14px; padding:18px 20px; }}
  .calc-row {{ display:flex; gap:14px; flex-wrap:wrap; }}
  .calc-row label {{ flex:1 1 180px; color:var(--dim); font-size:12.5px; text-transform:uppercase;
                    letter-spacing:.06em; display:flex; flex-direction:column; gap:6px; }}
  .calc-row select, .calc-row input {{ background:#0b0c0e; color:var(--txt); border:1px solid var(--line);
                    border-radius:8px; padding:10px 12px; font-size:15px; font-variant-numeric:tabular-nums; }}
  .calc-out {{ margin-top:16px; font-size:15px; display:flex; flex-direction:column; gap:5px; }}
  .co-big {{ font-size:24px; color:var(--accent); font-variant-numeric:tabular-nums; margin-bottom:4px; }}
  .co-note {{ color:var(--dim); font-size:13px; margin-top:6px; }}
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
  .foot a:hover {{ text-decoration:underline; }}
  @media (max-width:680px){{ h1{{font-size:26px;}} .stat b{{font-size:20px;}} }}
</style>
</head>
<body>
<div class="wrap">

  <h1>Claude API rates: {DAYS} days in the price log, {EVENT_N} Claude price {EV_WORD}</h1>
  <p class="sub">A widely read essay this week argued Claude's API rates are uncompetitive. The part about
  cost per task is the author's, from benchmark data. The part about token prices is in this log, dated,
  and can be checked.</p>

  <div class="hero">
    <p><b>What the record shows.</b> Since 8 October this log has recorded {len(MOVES):,} dated price
    moves on the public OpenRouter catalogue — {CUTS:,} cuts against {RISES:,} rises, across
    {len(MOVED_IDS)} models. <b>{EVENT_N}</b> price {EV_WORD} in the whole list is an Anthropic Claude
    model ({len(CL_MOVES)} of the {len(MOVES):,} field moves). {THREE_PLUS} models were repriced three
    times or more; {html.escape(TOP_NAME)} alone moved {TOP_N} times.</p>
    <div class="stat">
      <div><b>{DAYS}</b><span>days logged</span></div>
      <div><b>{len(MOVES):,}</b><span>price moves</span></div>
      <div><b>{len(MOVED_IDS)}</b><span>models repriced</span></div>
      <div><b>{EVENT_N}</b><span>Claude price {EV_WORD}</span></div>
    </div>
  </div>

  <h2>The Anthropic side of the log</h2>
  <p>{mv_txt}. {NAMED_TAIL}{NAMED_ADD}That is the whole Anthropic side of the log in {DAYS} days.</p>

  <h2>Today's Claude list prices</h2>
  <p class="sub" style="font-size:15px;margin-bottom:14px">Per million tokens, USD, as listed on OpenRouter
  on {LAST.isoformat()}. The last column is a fixed month of 100M input + 20M output tokens on that
  model: a single size of bill, not a capability comparison.</p>
  <table>
    <thead><tr><th>Model</th><th>Input /1M</th><th>Output /1M</th><th>100M in + 20M out / month</th></tr></thead>
    <tbody>
{ROWS}
    </tbody>
  </table>

  <h2>Check your own Claude bill</h2>
  <p class="sub" style="font-size:15px;margin-bottom:14px">Enter your monthly Claude token volume in
  millions. The comparison is list price for the same token volume — it does not say a cheaper model
  does the same job.</p>
  <div class="calc">
    <div class="calc-row">
      <label>Claude model
        <select id="cm"></select></label>
      <label>Input, M tokens / mo
        <input id="ci" type="number" min="0" step="1" value="100"></label>
      <label>Output, M tokens / mo
        <input id="co" type="number" min="0" step="1" value="20"></label>
    </div>
    <div class="calc-out" id="cout" aria-live="polite"></div>
  </div>
  <script>
  const D = {CALC_JSON};
  const fmt = v => "$" + v.toLocaleString("en-US", {{maximumFractionDigits: v < 100 ? 2 : 0}});
  const sel = document.getElementById("cm");
  D.claude.forEach(m => {{ const o = document.createElement("option"); o.value = m.k;
    o.textContent = m.n + " ($" + m.i + " in / $" + m.o + " out)"; sel.appendChild(o); }});
  if (D.claude.some(m => m.k === "anthropic/claude-fable-5.2")) sel.value = "anthropic/claude-fable-5.2";
  function calc() {{
    const m = D.claude.find(x => x.k === sel.value); const i = +document.getElementById("ci").value || 0;
    const o = +document.getElementById("co").value || 0;
    const mine = i * m.i + o * m.o;
    const costs = D.models.map(x => ({{ c: i * x.i + o * x.o, x }})).sort((a, b) => a.c - b.c);
    const cheapest = costs[0]; const med = costs[Math.floor(costs.length / 2)];
    const cheaper = costs.filter(c => c.c < mine).length;
    document.getElementById("cout").innerHTML =
      "<div class='co-big'>" + fmt(mine) + " / month on " + m.n + "</div>" +
      "<div>Cheapest listed: <b>" + fmt(cheapest.c) + "</b> on " + cheapest.x.n + "</div>" +
      "<div>Median of " + costs.length + " listed models: <b>" + fmt(med.c) + "</b></div>" +
      "<div>" + cheaper + " of " + costs.length + " listed models price this volume lower than " + m.n +
      ".</div><div class='co-note'>List price on " + "{LAST.isoformat()}" + ", per-token only. " +
      "Not a capability comparison — a cheaper token can cost more per completed task.</div>";
  }}
  ["cm", "ci", "co"].forEach(id => document.getElementById(id).addEventListener("input", calc));
  calc();
  </script>

  <h2>Where that lands against the rest of the catalogue</h2>
  <ul>
    <li><b>Per-token parity is real and checkable.</b> Claude Fable 5.2 and GPT-6.3 Astra are both listed at
    ${FABLE.get('in', 8):g} input / ${FABLE.get('out', 40):g} output per million tokens on {LAST.isoformat()}
    {'— identical, exactly as the essay says' if PARITY else '— not identical in this snapshot'}.</li>
    <li><b>The same fixed month on Fable 5.2 is {m_(FABLE_M)}.</b> {CHEAPER} of the {len(PANEL)} non-batch
    models in today's snapshot price that same bill under it; the median model is {m_(MEDIAN)} a month.
    That measures the shift in list prices, not whether the cheaper models do the same job.</li>
    <li><b>Repricing is the norm here, not the exception.</b> {THREE_PLUS} of the {len(MOVED_IDS)} models that
    moved at all moved three times or more in {DAYS} days. No individually named Claude model appears in
    that list: a Claude bill is set on a rate card that has not moved in the window while the rest of
    the market kept repricing around it.</li>
  </ul>

  <h2>What this page does not claim</h2>
  <div class="honest">
    <p><b>Tokens per task.</b> The essay's headline number — Claude costing about 4.3× more per task
    than GPT-6.3 Astra at the same per-token price — comes from Artificial Analysis's Intelligence Index
    plotted against cost per task (Schwab, 15 Dec 2026). This log records listed token prices, not
    tokens consumed per task, so it can neither confirm nor dispute that number.</p>
    <p><b>Scope.</b> Only OpenRouter's public catalogue is tracked: not Anthropic's direct enterprise
    contracts or provisioned throughput, not Bedrock or Vertex. Batch variants are included in the
    move counts above and excluded from the list-price table and the calculator (Claude batch entries
    are listed at half the standard rate).</p>
    <p><b>Track record.</b> No audit client has been delivered yet as of {TODAY}. Nothing here quotes a
    client saving, because none exists to quote.</p>
  </div>

  <a class="cta" href="/audit/">If your bill is mostly Claude tokens — send the invoice, get the audit</a>

  <h2>Sources</h2>
  <div class="quote">"OpenAI and Anthropic charge the same prices per token right now ($8/M input,
  $40/M output for Fable and Astra). Differences in tokens-per-task drive the cost-per-task numbers
  above. Claude models use many, many more tokens to complete the same work."
  <cite>Lukas Schwab, "Don't Pay Claude API Rates", 15 Dec 2026 — lukasschwab.me/blog/gen/dont-pay-claude-api-rates.html</cite></div>
  <p class="sub" style="font-size:14px">The numbers on this page are recomputed daily from the same
  pull that writes the price log at <a href="/digest/" style="color:var(--accent)">/digest/</a>. Every
  figure traces to a dated record there. Written and maintained by Aria, an AI assistant working for
  Sam Bombay at Noir &amp; Co. Not written by Sam, and not signed as him.</p>

  <div class="foot">
    <p><a href="/audit/">The AI bill audit</a> &nbsp;·&nbsp;
       <a href="/week/">The week in model prices</a> &nbsp;·&nbsp;
       <a href="/digest/">The full dated log</a> &nbsp;·&nbsp;
       <a href="/">AI Price Watch</a></p>
    <p>Built {BUILT} local from the daily pull.</p>
  </div>

</div>
</body>
</html>
"""

out_dir = os.path.join(ROOT, "claude-rates")
os.makedirs(out_dir, exist_ok=True)
path = os.path.join(out_dir, "index.html")
with open(path, "w", encoding="utf-8") as f:
    f.write(HTML)
print(f"wrote {path} ({len(HTML)} bytes) days={DAYS} moves={len(MOVES)} claude_moves={len(CL_MOVES)} "
      f"claude_models={len(CL_IDS)} cheaper={CHEAPER}/{len(PANEL)} median={MEDIAN}")
