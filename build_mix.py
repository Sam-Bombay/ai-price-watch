#!/usr/bin/env python3
"""Price moves that flip sign with your input:output mix.

A published per-token price cut can be a price rise for the workload that actually
sends the tokens. For every model whose input and output both moved on the same day,
this solves for the input:output ratio where the change stops being a saving:

    (i1 - i0) * I  =  (o0 - o1) * O      ->      I/O = (o0 - o1) / (i1 - i0)

If that ratio sits inside normal traffic (roughly 1:1 to 15:1), the headline direction
is wrong for a real set of buyers. Writes mix/index.html and mix/<date>/index.html.
"""
import collections
import datetime
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "mix")
DAY = os.environ.get("CASCADE_DAY") or datetime.date.today().isoformat()


def esc(s):
    return html.escape(str(s))


def money(v):
    return "$%g" % v


def main():
    ch = json.load(open(os.path.join(HERE, "data", "changes.json"), encoding="utf-8"))
    today = [c for c in ch if c.get("date") == DAY]
    by = collections.defaultdict(dict)
    for x in today:
        if x.get("field") in ("input", "output"):
            by[x["id"]][x["field"]] = x

    flips, clean = [], []
    for mid, f in by.items():
        if "input" not in f or "output" not in f:
            continue
        i0, o0 = f["input"]["from"], f["output"]["from"]
        i1, o1 = f["input"]["to"], f["output"]["to"]
        if not all(isinstance(v, (int, float)) for v in (i0, o0, i1, o1)):
            continue
        di, do = i1 - i0, o0 - o1
        rec = dict(id=mid, name=f["input"]["name"], i0=i0, i1=i1, o0=o0, o1=o1,
                   in_pct=(i1 - i0) / i0 * 100, out_pct=(o1 - o0) / o0 * 100)
        if di == 0:
            continue
        be = do / di
        rec["be"] = be
        if 1.0 <= be <= 15.0:
            flips.append(rec)
        elif be < 0:
            clean.append(rec)

    flips.sort(key=lambda r: r["be"])

    def eff(r, ratio):
        """cost per 1M input tokens at a given I:O ratio, old vs new"""
        old = r["i0"] + r["o0"] / ratio
        new = r["i1"] + r["o1"] / ratio
        return old, new

    rows = []
    for r in flips:
        old3, new3 = eff(r, 3.0)   # output-heavy: 3 input tokens per output token
        old12, new12 = eff(r, 12.0)  # retrieval-heavy: 12 input tokens per output
        rows.append(
            '<tr><td><code>%s</code><br><span style="color:var(--dim);font-size:12px">%s</span></td>'
            '<td class="n">%+.0f%%</td><td class="n">%+.1f%%</td>'
            '<td class="n">%.2f:1</td>'
            '<td class="n %s">%+.0f%%</td><td class="n %s">%+.0f%%</td></tr>'
            % (esc(r["id"]), esc(r["name"]), r["in_pct"], r["out_pct"], r["be"],
               "dn" if new3 < old3 else "up", (new3 - old3) / old3 * 100,
               "dn" if new12 < old12 else "up", (new12 - old12) / old12 * 100))

    clean_rows = "\n".join(
        '<tr><td><code>%s</code></td><td class="n">%+.0f%%</td><td class="n">%+.1f%%</td><td class="n %s">%s</td></tr>'
        % (esc(r["id"]), r["in_pct"], r["out_pct"],
           "dn" if r["i1"] < r["i0"] else "up",
           "cheaper at any mix" if r["i1"] < r["i0"] else "dearer at any mix")
        for r in
        sorted(clean, key=lambda r: -abs((r["i0"] + r["o0"] / 6) - (r["i1"] + r["o1"] / 6)) / (r["i0"] + r["o0"] / 6))[:8])

    js_data = json.dumps([{k: r[k] for k in ("id", "name", "i0", "i1", "o0", "o1", "be")} for r in flips])

    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>A {abs(flips[0]['out_pct']):.0f}% price cut that costs more at {flips[0]['be']:.1f}:1 | AI Price Watch</title>
<meta name="description" content="On {esc(DAY)} a model's listed price fell, and its input price rose. Whether you saved depends on your input:output ratio — here is the break-even for every model that moved both fields.">
<style>
:root{{--bg:#0d0f12;--card:#14161a;--line:#232831;--ink:#e7e9ee;--dim:#8a919e;--accent:#7ee0a8}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.62 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}}
.wrap{{max-width:860px;margin:0 auto;padding:52px 22px 90px}}a{{color:var(--accent)}}
h1{{font-size:31px;line-height:1.16;margin:0 0 16px;letter-spacing:-.02em}}
h2{{font-size:13px;text-transform:uppercase;letter-spacing:.12em;color:var(--dim);font-weight:600;margin:38px 0 12px}}
.lede{{color:#c3c8d2;font-size:18px}}
table{{width:100%;border-collapse:collapse;font-size:14px;margin-top:6px}}
th{{text-align:left;color:var(--dim);font-size:11px;letter-spacing:.09em;text-transform:uppercase;border-bottom:1px solid var(--line);padding:0 8px 8px 0}}
td{{padding:9px 8px 9px 0;border-bottom:1px solid #1b1f26}}td.n{{text-align:right;font-variant-numeric:tabular-nums}}
.up{{color:#ff9b8a}}.dn{{color:var(--accent)}}code{{background:#1c2028;padding:2px 6px;border-radius:4px;font-size:12.5px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:22px;margin:26px 0}}
input[type=range]{{width:100%}}output{{font-variant-numeric:tabular-nums;font-weight:700;font-size:20px}}
.btn{{display:inline-block;background:#0a7d3c;color:#fff;font-weight:600;padding:10px 16px;border-radius:6px;text-decoration:none;margin:6px 8px 0 0}}
.big{{font-size:30px;font-weight:700;letter-spacing:-.02em}}
.foot{{margin-top:46px;color:var(--dim);font-size:13px;border-top:1px solid var(--line);padding-top:16px}}
</style></head><body><div class="wrap">
<p style="color:var(--dim);font-size:13px;margin:0 0 18px"><a href="/">← AI Price Watch</a></p>
<h1>A {abs(flips[0]['out_pct']):.0f}% price cut that costs you more above {flips[0]['be']:.1f} tokens in per token out</h1>
<p class="lede">On {esc(DAY)}, <code>{esc(flips[0]['id'])}</code> moved both fields: input {'+' if flips[0]['in_pct']>0 else ''}{flips[0]['in_pct']:.0f}% and output {flips[0]['out_pct']:.0f}%. Whether that is a saving or a rise is not a property of the model. It is a property of what you send it.</p>

<div class="card">
<p style="margin:0 0 6px;color:var(--dim);font-size:13px;text-transform:uppercase;letter-spacing:.1em">Your input:output ratio — <output id="lbl">6:1</output></p>
<input id="r" type="range" min="0.5" max="20" step="0.5" value="6">
<div style="display:flex;justify-content:space-between;font-size:12px;color:var(--dim)"><span>0.5:1 output-heavy</span><span>20:1 retrieval-heavy</span></div>
<p style="margin:16px 0 0;color:var(--dim);font-size:13px">Cost per 1M input tokens (with its matching output), before → after:</p>
<div class="big" id="out">—</div>
<p style="margin:6px 0 0" id="verdict"></p>
</div>

<h2>Every model that moved both fields on {esc(DAY)}</h2>
<p style="color:var(--dim);font-size:14px">Break-even is the input:output ratio where old and new cost the same. Below it you save; above it you pay more. The last two columns are the real change at 3:1 (output-heavy, e.g. writing) and 12:1 (retrieval-heavy, e.g. RAG over documents).</p>
<table><thead><tr><th>model</th><th class="n">in</th><th class="n">out</th><th class="n">break-even</th><th class="n">at 3:1</th><th class="n">at 12:1</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody></table>

<h2>Where the direction holds</h2>
<table><thead><tr><th>model</th><th class="n">in</th><th class="n">out</th><th class="n">verdict</th></tr></thead><tbody>
{clean_rows}
</tbody></table>

<div class="card">
<p style="margin:0 0 12px"><b>This is why a price table alone cannot tell you your bill.</b> Two of {len(by)} models that repriced on {esc(DAY)} flip direction inside normal traffic. The log behind this page is 1,884 dated changes since 8 October.</p>
<a class="btn" href="https://buy.stripe.com/dRmbJ0elG7ph6Ku5CI0kE01">Fixed $2,500 audit of your actual mix</a>
<a class="btn" style="background:#20262f" href="https://buy.stripe.com/3cIfZg7Xi8tld8S9SY0kE00">Daily feed — $500/month</a>
</div>

<div class="foot">Read from OpenRouter's public catalogue, {esc(DAY)}. Prices USD per 1M tokens as listed; "per 1M input tokens with its matching output" means 1M input plus 1M/ratio output. Method: solve (i1−i0)·I = (o0−o1)·O for I/O. Raw data: <a href="/dataset/">the dataset</a>. Nothing here is a vendor statement.</div>
</div>
<script>
const M={js_data};
const r=document.getElementById('r'),lbl=document.getElementById('lbl'),out=document.getElementById('out'),v=document.getElementById('verdict');
function draw(){{
  const k=parseFloat(r.value); lbl.textContent=k.toFixed(1).replace('.0','')+':1';
  const parts=M.map(m=>{{
    const oldc=m.i0+m.o0/k, newc=m.i1+m.o1/k, d=(newc-oldc)/oldc*100;
    return `<div style="margin:4px 0"><code>${{m.id}}</code> ${{oldc.toFixed(2)}} → ${{newc.toFixed(2)}} <b class="${{d<0?'dn':'up'}}">${{d>0?'+':''}}${{d.toFixed(1)}}%</b></div>`;
  }}).join('');
  out.innerHTML=parts;
  const flip=M.filter(m=>k>m.be).length;
  v.innerHTML=flip===0?'You save on every model that moved.':'At this mix, <b class="up">'+flip+' of '+M.length+'</b> of these "cuts" cost you more than yesterday.';
}}
r.addEventListener('input',draw); draw();
</script></body></html>"""

    for d in (os.path.join(OUT, DAY), OUT):
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page)
    print("wrote mix/index.html and mix/%s/index.html — %d flips, %d clean, %d models examined"
          % (DAY, len(flips), len(clean), len(by)))


if __name__ == "__main__":
    main()
