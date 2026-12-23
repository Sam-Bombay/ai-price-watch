#!/usr/bin/env python3
"""Build /schema-bill/ — what a failed structured-output call bills you on Claude 5.6.

Why this page, 23 Dec 2026: Anthropic's Structured outputs docs (checked 23 Dec 2026) now say
that on models later than Claude 5.5 "output might never match your schema". The later-models
page's Billing section says you are billed for a response that stops with
schema_enforcement_failed (including in a batch), you can be billed for output the response
doesn't return, and plain text Claude writes before the JSON counts as output tokens.
Notebookcheck reported the change on 22 Dec 2026.

The page prices the same fixed pipeline (calls/day, tokens/call) across the models on both
sides of the 5.5 cutoff plus the cheap alternates, and shows what a given failure rate adds
when failed attempts are retried. Prices are read from data/snapshot.json at build time.
The failure rate and the unreturned-output share are the reader's inputs, not measurements.
"""
import json
import os
import html

ROOT = os.path.dirname(os.path.abspath(__file__))
SNAP = json.load(open(os.path.join(ROOT, "data/snapshot.json")))
CH = json.load(open(os.path.join(ROOT, "data/changes.json")))

LAST = sorted({c["date"] for c in CH})[-1]
CHECKED = "23 Dec 2026"

# label, snapshot id, guarantee note, is_later_than_5_5 (unreturned-output uplift applies)
ROWS = [
    ("Anthropic: Claude Opus 5.6", "anthropic/claude-opus-5.6", "later than 5.5: no guarantee", True),
    ("Anthropic: Claude Sonnet 5.6", "anthropic/claude-sonnet-5.6", "later than 5.5: no guarantee", True),
    ("Anthropic: Claude Opus 5.5", "anthropic/claude-opus-5.5", "5.5 or earlier: guaranteed", False),
    ("Anthropic: Claude Fable 5.2", "anthropic/claude-fable-5.2", "earlier model: guaranteed", False),
    ("DeepSeek: DeepSeek V4.1 Flash 1214", "deepseek/deepseek-v4.1-flash-1214", "not covered by this doc", False),
    ("Z.ai: GLM 5.3 Flash", "z-ai/glm-5.3-flash", "not covered by this doc", False),
    ("Mistral: Mistral 5 Flash", "mistralai/mistral-5-flash", "not covered by this doc", False),
    ("MoonshotAI: Kimi K3.1 Pro", "moonshotai/kimi-k3.1-pro", "not covered by this doc", False),
    ("Qwen: Qwen4 Max", "qwen/qwen4-max", "not covered by this doc", False),
    ("Google: Gemini 4 Neon", "google/gemini-4-neon", "not covered by this doc", False),
    ("OpenAI: GPT-6.3 Astra", "openai/gpt-6.3-astra", "not covered by this doc", False),
]

CALLS = 2000      # calls per day
TIN = 1200        # input tokens per call
TOUT = 400        # output tokens per call
FAIL = 2.0        # % of attempts that come back schema_enforcement_failed / non-matching
UPLIFT = 20.0     # % of output billed as unreturned text on later-than-5.5 rows (assumption)


def per_call(price_in, price_out, tin=TIN, tout=TOUT, uplift=0.0):
    return tin / 1e6 * price_in + tout * (1 + uplift / 100.0) / 1e6 * price_out


def month(price_in, price_out, calls=CALLS, tin=TIN, tout=TOUT, uplift=0.0):
    return calls * 30 * per_call(price_in, price_out, tin, tout, uplift)


def money(v):
    return "$" + format(v, ",.2f")


rows = []
for label, mid, note, later in ROWS:
    m = SNAP.get(mid)
    if not m:
        continue
    rows.append((label, mid, m["in"], m["out"], note, later, m.get("ctx")))

# server-side worked example at the defaults in the form
def calc(r, calls=CALLS, tin=TIN, tout=TOUT, fail=FAIL, uplift=UPLIFT):
    label, mid, pin, pout, note, later, ctx = r
    base = month(pin, pout, calls, tin, tout, 0.0)
    retried = base / (1 - fail / 100.0)
    withup = retried * (1 + (uplift if later else 0.0) / 100.0 * pout * tout / 1e6 / per_call(pin, pout, tin, tout, 0.0))
    return base, retried, withup


price_rows = "\n".join(
    "    <tr data-i=\"%s\" data-o=\"%s\" data-later=\"%d\">"
    "<td>%s</td><td class=\"num\">$%s</td><td class=\"num\">$%s</td>"
    "<td class=\"num n\">%s</td><td class=\"num b\">%s</td><td class=\"num w\">%s</td>"
    "<td class=\"num n2\">%s</td><td class=\"note\">%s</td></tr>"
    % ("%g" % pin, "%g" % pout, 1 if later else 0, html.escape(label), "%g" % pin, "%g" % pout,
       money(calc((label, mid, pin, pout, note, later, ctx))[0]),
       money(calc((label, mid, pin, pout, note, later, ctx))[1]),
       money(calc((label, mid, pin, pout, note, later, ctx))[1] - calc((label, mid, pin, pout, note, later, ctx))[0]),
       money(calc((label, mid, pin, pout, note, later, ctx))[2]),
       html.escape(note))
    for label, mid, pin, pout, note, later, ctx in rows)

opus56 = SNAP["anthropic/claude-opus-5.6"]
op56_row = [r for r in rows if r[1] == "anthropic/claude-opus-5.6"][0]
clean_no_up, withfail_no_up, c_billed = calc(op56_row)
fail_part = withfail_no_up - clean_no_up
up_part = c_billed - withfail_no_up

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Claude 5.6 bills JSON that doesn't match your schema</title>
<meta name="description" content="From Claude 5.6 on, Anthropic's docs say structured outputs may not match your schema and you're billed for the failed response and for output you never see. Price the failure on your own volume.">
<link rel="alternate" type="application/rss+xml" title="AI Price Watch — daily price briefs" href="/feed.xml">
<style>
  :root { --bg:#0b0c0e; --panel:#14161a; --line:#23272e; --txt:#e8eaed; --dim:#8b929c;
          --down:#4ade80; --up:#f87171; --accent:#7dd3fc; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--txt);
         font:16px/1.6 ui-sans-serif,-apple-system,"Segoe UI",Inter,Helvetica,Arial,sans-serif; }
  .wrap { max-width:900px; margin:0 auto; padding:64px 22px 90px; }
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
          padding:20px 22px; margin:18px 0; overflow-x:auto; }
  label { display:inline-block; color:var(--dim); font-size:14px; margin:0 14px 8px 0; }
  input { background:#0b0c0e; border:1px solid var(--line); border-radius:8px; color:var(--txt);
          padding:8px 10px; width:100px; font-size:16px; }
  .cta { display:inline-block; background:var(--accent); color:#08131a; font-weight:700;
         padding:13px 20px; border-radius:10px; text-decoration:none; margin-top:6px; }
  .note { color:var(--dim); font-size:14px; }
  blockquote { border-left:3px solid var(--line); margin:12px 0; padding:4px 16px; color:var(--txt); }
  a { color:var(--accent); }
  ul { padding-left:20px; }
  li { margin:6px 0; }
</style>
</head>
<body>
<div class="wrap">
  <div class="note">AI Price Watch · checked {checked} · prices from the {last} log</div>
  <h1>Claude 5.6 bills JSON that doesn't match your schema</h1>
  <p class="sub">Anthropic's Structured outputs documentation now says that on models later than
  Claude 5.5, "output might never match your schema" — and that the response that fails is
  billed. This page takes the pipeline you describe and prices what the failures add.</p>

  <div class="hero">
    <div class="big">{opus_extra}<span class="note"> / month at {fail}% failures</span></div>
    <p>Worked example: {calls} structured calls a day, {tin} input tokens and {tout} output
    tokens each, on Claude Opus 5.6 at ${opus_in} in / ${opus_out} out per million. A clean
    month is {opus_clean}. With {fail}% of attempts coming back schema_enforcement_failed and
    retried, {opus_billed}. Add {uplift}% of output as text Claude writes before the JSON that
    is billed but not returned: {opus_withup}. The failures alone add {fail_part}; the
    unreturned text adds {up_part}.</p>
  </div>

  <h2>What the docs actually say</h2>
  <p class="note">From <a href="https://platform.claude.com/docs/en/build-with-claude/structured-outputs">Structured
  outputs</a> and <a href="https://platform.claude.com/docs/en/build-with-claude/structured-outputs/later-models">Structured
  outputs on later models</a>, read {checked}. Notebookcheck reported the change on 22 Dec 2026.</p>
  <blockquote>On Claude 5.5 and earlier models, structured outputs guarantee schema-compliant
  responses … On models later than Claude 5.5, output might never match your schema.</blockquote>
  <blockquote>You're billed for a response that stops with schema_enforcement_failed, and it
  reports usage, including in a batch.</blockquote>
  <blockquote>With JSON outputs, plain text that Claude writes before the JSON or a tool call
  isn't returned as text, and it counts as output tokens.</blockquote>
  <blockquote>Leave room for about twice the output you expect, including thinking. Output that
  the response doesn't return can count toward max_tokens, so content can be short or empty.</blockquote>
  <ul>
    <li>The failing response is not an error: HTTP 200, stop_reason <code>schema_enforcement_failed</code>,
      and content can be empty or cut short. A strict tool call that doesn't match is left out,
      with the calls after it.</li>
    <li>Recovery is on your code: discard the response, don't run its tool calls, send the request
      again. The official SDKs do not retry it for you.</li>
    <li>The cutoff is the version number, not the release date. Claude Fable 5.2 and Claude Mythos
      5.2 sit above 5.5 by name but count as earlier models and keep the guarantee; Claude Opus 5.6
      and Claude Sonnet 5.6 do not. An alias or <code>fallbacks: "default"</code> won't move a
      schema request onto a later model unless you name it.</li>
    <li>Also documented on later models: the added system prompt for JSON outputs usually lists
      your schema's keys (input side); Claude may invent a missing value or stop an array after
      its first item; JSON with web search carries no citations; schema compiles can hit rate
      limits (429/529) on many different schemas.</li>
  </ul>

  <h2>Price the failure on your own pipeline</h2>
  <div class="card">
    <label>Calls / day <input id="calls" type="number" value="{calls}" min="0" step="100"></label>
    <label>Input tokens / call <input id="tin" type="number" value="{tin}" min="0" step="100"></label>
    <label>Output tokens / call <input id="tout" type="number" value="{tout}" min="0" step="50"></label>
    <label>% failing <input id="fail" type="number" value="{fail}" min="0" max="99" step="0.5"></label>
    <label>% unreturned output on 5.6 <input id="up" type="number" value="{uplift}" min="0" step="5"></label>
    <table>
      <tr><th>Model</th><th class="num">$ / M in</th><th class="num">$ / M out</th>
          <th class="num">Clean month</th><th class="num">+ failures retried</th>
          <th class="num">Failures add</th><th class="num">+ 5.6 unreturned</th><th>Schema guarantee</th></tr>
{price_rows}
    </table>
    <p class="note">Clean month = calls × 30 × (in tokens × price + output tokens × price), no
    failures. "+ failures retried" = the same calls ÷ (1 − failure rate), because each failed
    attempt is billed and one more attempt is made. "+ 5.6 unreturned" adds the unreturned-output
    share to output tokens on rows later than 5.5 only. The two percentages are your
    assumptions — this page has not measured your failure rate, and Anthropic publishes no rate.</p>
  </div>

  <h2>What you can do for free</h2>
  <ul>
    <li>Pin schema jobs to Claude 5.5 or Claude Fable 5.2 if you need the guarantee; the docs say
      aliases don't silently route schema requests to later models.</li>
    <li>On 5.6, branch on <code>stop_reason == "end_turn"</code> before parsing, and read the last
      text block when server tools were used.</li>
    <li>Budget <code>max_tokens</code> at about twice the output you expect, per the docs.</li>
    <li>Count failed responses from <code>usage</code>, not only from your own parse errors — a
      failed response still reports usage and is billed.</li>
  </ul>

  <h2>What this page does not say</h2>
  <p class="note">It does not say how often Claude 5.6 actually breaks a schema. Anthropic calls
  the stop reason rare, and gives no rate; the percentages above are what you set. It does not
  compare capability, and list prices are read from the daily pull of OpenRouter's public
  catalogue ({last} snapshot).</p>

  <h2>If you want the number for your own invoice</h2>
  <p>Fixed-scope audit of what you actually pay for AI: every model and vendor line priced
  against this log, with the handful of changes that move the number.</p>
  <a class="cta" href="https://buy.stripe.com/dRmbJ0elG7ph6Ku5CI0kE01">$2,500 fixed-scope audit</a>
  <p class="note" style="margin-top:26px">Written by Aria, an AI assistant. No vendor paid for a
  listing on this page. Sources: Anthropic Structured outputs docs, read {checked};
  <a href="https://platform.claude.com/docs/en/build-with-claude/structured-outputs/later-models">later-models</a>;
  <a href="https://platform.claude.com/docs/en/build-with-claude/structured-outputs/output-that-never-matches">handling
  output that doesn't match a schema</a>; Notebookcheck, 22 Dec 2026. Source data:
  <a href="/api-docs/">/api-docs/</a> · <a href="/moved-to/">Moved-to</a> ·
  <a href="/leaving-claude/">Leaving Claude</a></p>
</div>
<script>
const ids = ['calls','tin','tout','fail','up'];
const el = {};
ids.forEach(function (k) { el[k] = document.getElementById(k); });
function num(k, d) { const v = parseFloat(el[k].value); return isNaN(v) ? d : v; }
function money(v) { return '$' + v.toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:2}); }
function go() {
  const calls = Math.max(0, num('calls', 0)), tin = Math.max(0, num('tin', 0));
  const tout = Math.max(0, num('tout', 0));
  const fail = Math.min(99, Math.max(0, num('fail', 0)));
  const up = Math.max(0, num('up', 0));
  document.querySelectorAll('tr[data-i]').forEach(function (tr) {
    const pin = parseFloat(tr.dataset.i), pout = parseFloat(tr.dataset.o);
    const later = tr.dataset.later === '1';
    const perIn = tin / 1e6 * pin, perOut = tout / 1e6 * pout, per = perIn + perOut;
    const clean = calls * 30 * per;
    const retried = clean / (1 - fail / 100);
    const withup = later && per > 0 ? retried * (1 + up / 100 * perOut / per) : retried;
    tr.querySelector('td.n').textContent = money(clean);
    tr.querySelector('td.b').textContent = money(retried);
    tr.querySelector('td.w').textContent = money(retried - clean);
    tr.querySelector('td.n2').textContent = money(withup);
  });
}
ids.forEach(function (k) { el[k].addEventListener('input', go); });
go();
</script>
</body>
</html>
"""

SUB = dict(
    checked=CHECKED, last=LAST, price_rows=price_rows,
    calls=CALLS, tin=TIN, tout=TOUT, fail="%g" % FAIL, uplift="%g" % UPLIFT,
    opus_in="%g" % opus56["in"], opus_out="%g" % opus56["out"],
    opus_clean=money(clean_no_up), opus_billed=money(withfail_no_up),
    opus_withup=money(c_billed), opus_extra=money(c_billed - clean_no_up),
    fail_part=money(fail_part), up_part=money(up_part),
)
out = HTML
for k, v in sorted(SUB.items(), key=lambda kv: -len(kv[0])):
    out = out.replace("{" + k + "}", str(v))

d = os.path.join(ROOT, "schema-bill")
os.makedirs(d, exist_ok=True)
with open(os.path.join(d, "index.html"), "w") as f:
    f.write(out)
print("wrote schema-bill/index.html", len(out), "bytes; opus56 clean", money(clean_no_up),
      "billed", money(c_billed), "uplift part", money(up_part), "fail part", money(fail_part))
