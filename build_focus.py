#!/usr/bin/env python3
"""
build_focus.py — publish the price log as a FOCUS 1.5 SKU Price dataset (preview).

Why: the FinOps Foundation ratified FOCUS 1.5 on 3 Dec 2026 and announced it on 10 Dec.
The SKU Price dataset is the largest new piece and it is a PREVIEW — the spec says it is
"delivered as a snapshot of the current price list" and that practitioners reconstruct
price history "by combining successive snapshots and comparing them using SKU Price
Effective Start and End". The spec also notes a provider may not deliver history at all.

We have 2,000+ dated price events over 66 days. The one thing we can publish that nobody
else has is that history in the exact shape the preview asks for.

Column names and semantics taken from specification/datasets/sku_price/dataset.md in
FinOps-Open-Cost-and-Usage-Spec/FOCUS_Spec (main branch, read 16 Dec 2026) — 23 columns,
alphabetical order.

Stated limits (page + file): ServiceProviderName is OpenRouter, i.e. the list prices it
publishes for routing to these models, not each developer's own rate card; input and output
tokens only, no cache SKUs because the catalogue does not publish them; effective start is
null ("earliest available") for any first record we only know through a change, because
tracking began 8 Oct 2026; model identity is text in SkuPriceDescription because the
recommended FOCUS-defined properties live in the Cost and Usage SkuPriceDetails column, so
they are emitted separately in sku_price_details.json; preview status means no conformance
claim is made.
"""
import csv, json, re, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "focus"
OUT.mkdir(exist_ok=True)

COLS = ["ChargeCategory", "CommitmentDiscountCategory", "ContractId", "PricingCurrency",
        "PricingCurrencyCategory", "PricingRegionId", "PricingServiceName", "PricingUnit",
        "PurchaseDurationType", "PurchasePaymentModel", "QuantityTierMaximum",
        "QuantityTierMinimum", "ServiceProviderName", "SkuId", "SkuPriceCreated",
        "SkuPriceDescription", "SkuPriceEffectiveEnd", "SkuPriceEffectiveStart",
        "SkuPriceEligibility", "SkuPriceId", "SkuPriceLastUpdated", "UnitPrice",
        "UnitPriceType"]


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").upper()


def ts(d):
    return (d + "T00:00:00Z") if d else ""


def build_rows():
    FIELDKEY = {"input": "in", "output": "out"}
    latest = json.load(open(ROOT / "data/latest.json"))
    models = {m["id"]: m for m in latest["models"]}
    changes = json.load(open(ROOT / "data/changes.json"))
    asof = latest.get("updated") or datetime.date.today().isoformat()

    events = {}
    for c in changes:
        if c.get("field") in ("input", "output"):
            events.setdefault((c["id"], c["field"]), []).append(c)

    rows, details = [], {}
    for mid in sorted(set(models) | {i for i, _ in events}):
        m = models.get(mid)
        name = (m or {}).get("name") or mid.split("/")[-1]
        dev, _, fam = mid.partition("/")
        for field in ("input", "output"):
            evs = sorted(events.get((mid, field), []), key=lambda c: c["date"])
            current = (m or {}).get(FIELDKEY[field])
            if not evs and current is None:
                continue
            sku = "OPENROUTER-%s-%s" % (slug(mid), field.upper())
            details[sku] = {"ModelDeveloper": dev, "ModelFamily": fam or name,
                            "ModelId": mid, "ModelVersion": "", "TokenDirection": field}

            seq = []
            if not evs:
                seq.append((None, current))
            else:
                first_from = evs[0].get("from")
                if first_from is not None:
                    seq.append((None, first_from))
                for e in evs:
                    if e.get("to") is not None:
                        seq.append((e["date"], e["to"]))
                if current is not None and seq and seq[-1][1] != current:
                    seq.append((asof, current))
            if not seq:
                continue
            # collapse same-day moves to the day's final value: a zero-length
            # effective period is not a price period
            collapsed = []
            for start, val in seq:
                if collapsed and collapsed[-1][0] == start:
                    collapsed[-1] = (start, val)
                else:
                    collapsed.append((start, val))
            seq = collapsed

            for i, (start, val) in enumerate(seq):
                if val is None:
                    continue
                end = seq[i + 1][0] if i + 1 < len(seq) else None
                rows.append({
                    "ChargeCategory": "Usage",
                    "CommitmentDiscountCategory": "",
                    "ContractId": "",
                    "PricingCurrency": "USD",
                    "PricingCurrencyCategory": "Payable",
                    "PricingRegionId": "",
                    "PricingServiceName": "AI Model Inference",
                    "PricingUnit": "1,000,000 Tokens",
                    "PurchaseDurationType": "",
                    "PurchasePaymentModel": "",
                    "QuantityTierMaximum": "",
                    "QuantityTierMinimum": "0",
                    "ServiceProviderName": "OpenRouter",
                    "SkuId": sku,
                    "SkuPriceCreated": ts(start or "2026-10-08"),
                    "SkuPriceDescription": "%s — %s tokens, list price per 1M tokens" % (name, field),
                    "SkuPriceEffectiveEnd": ts(end),
                    "SkuPriceEffectiveStart": ts(start),
                    "SkuPriceEligibility": '{"IsGlobalScope":true}',
                    "SkuPriceId": sku + "-LIST",
                    "SkuPriceLastUpdated": ts(end or asof),
                    "UnitPrice": "%.6f" % float(val),
                    "UnitPriceType": "List",
                })
    return rows, details, changes, asof


def write_csv(rows):
    with open(OUT / "sku_price.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        w.writerows(rows)


def stats(rows, changes):
    skus = {}
    for r in rows:
        skus.setdefault(r["SkuId"], []).append(r)
    n_sku = len(skus)
    multi = sum(1 for v in skus.values() if len(v) > 1)
    first = {k: float(v[0]["UnitPrice"]) for k, v in skus.items()}
    last = {k: float(v[-1]["UnitPrice"]) for k, v in skus.items()}
    up = sum(1 for k in last if last[k] > first[k] + 1e-9)
    down = sum(1 for k in last if last[k] < first[k] - 1e-9)
    dates = sorted({c["date"] for c in changes})
    span = (datetime.date.fromisoformat(dates[-1]) - datetime.date.fromisoformat(dates[0])).days
    # reversals: a value that returns to the previous value on the next change.
    # Nine days of listing churn looks like this; a genuine repricing usually does not
    # snap straight back.
    rev = 0
    rev_sku = 0
    for v in skus.values():
        vals = [float(r["UnitPrice"]) for r in v]
        n = sum(1 for i in range(1, len(vals) - 1)
                if abs(vals[i - 1] - vals[i + 1]) < 1e-9 and abs(vals[i] - vals[i - 1]) > 1e-9)
        if n:
            rev_sku += 1
        rev += n
    return n_sku, multi, up, down, span, rev, rev_sku


CSS = """
:root{--bg:#0b0c0e;--panel:#14161a;--line:#23272e;--txt:#e8eaed;--dim:#8b929c;--acc:#7dd3a7}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;padding:32px 20px 80px}
main{max-width:860px;margin:0 auto}
h1{font-size:28px;line-height:1.2;margin:0 0 8px}
h2{font-size:18px;margin:36px 0 10px;padding-top:18px;border-top:1px solid var(--line)}
p,li{color:#c9ced6}
.dim{color:var(--dim);font-size:14px}
a{color:var(--acc)}
code{background:var(--panel);padding:1px 5px;border-radius:4px;font-size:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:18px 0}
.cell{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.cell b{display:block;font-size:22px;letter-spacing:-.02em}
.cell span{color:var(--dim);font-size:12px}
table{border-collapse:collapse;width:100%;font-size:14px;margin:10px 0}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--dim);font-weight:500}
ul{padding-left:20px}
.btn{display:inline-block;background:var(--acc);color:#08120c;padding:10px 16px;border-radius:8px;text-decoration:none;font-weight:600;margin:6px 8px 6px 0}
"""


def write_page(rows, changes, asof):
    n_sku, multi, up, down, span, rev, rev_sku = stats(rows, changes)
    p = []
    a = p.append
    a("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">")
    a("<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">")
    a("<title>AI model prices in FOCUS 1.5 SKU Price shape — AI Price Watch</title>")
    a("<meta name=\"description\" content=\"%d AI model token SKUs as a FOCUS 1.5 SKU Price "
      "dataset (preview), effective dates reconstructed from %d dated price events.\">"
      % (n_sku, len(changes)))
    a("<style>%s</style></head><body><main>" % CSS)
    a("<p class=\"dim\"><a href=\"/\">AI Price Watch</a> · <a href=\"/digest/\">daily digests</a> · "
      "<a href=\"/finops\">partner worksheet</a></p>")
    a("<h1>FOCUS 1.5 SKU Price shape: %d AI model token SKUs, with the history</h1>" % n_sku)
    a("<p>The FinOps Foundation ratified FOCUS 1.5 on 3 December 2026 and announced it on 10 "
      "December. Its largest new piece is the SKU Price dataset, and it ships as a <b>preview</b>. "
      "The spec says the dataset is a snapshot of the current price list, that a provider may not "
      "deliver history at all, and that history is reconstructed \"by combining successive snapshots "
      "and comparing them using SKU Price Effective Start and Effective End\".</p>")
    a("<p>That reconstruction is the work, and it is the reason this file exists. %s records, "
      "every period dated, from %s price events logged over %d days.</p>"
      % ("{:,}".format(len(rows)), "{:,}".format(len(changes)), span))
    a("<div class=\"grid\">")
    for big, small in (("{:,}".format(n_sku), "SKUs (input + output)"),
                       ("{:,}".format(len(rows)), "dated price records"),
                       ("{:,}".format(multi), "SKUs repriced at least once"),
                       (str(up), "higher than first seen"),
                       (str(down), "lower than first seen"),
                       (asof, "snapshot date")):
        a("<div class=\"cell\"><b>%s</b><span>%s</span></div>" % (big, small))
    a("</div>")
    a("<a class=\"btn\" href=\"/focus/sku_price.csv\">Download sku_price.csv</a>")
    a("<a class=\"btn\" href=\"/focus/sku_price_details.json\">Model properties (JSON)</a>")
    a("<h2>What is in the file</h2>")
    a("<p>All 23 columns of the dataset in the spec's alphabetical order. Pricing unit "
      "<code>1,000,000 Tokens</code>, currency <code>USD</code>, price type <code>List</code>, "
      "charge category <code>Usage</code>, eligibility <code>{\"IsGlobalScope\":true}</code>. "
      "One <code>SkuPriceId</code> per SKU+direction, with several records under it — one per "
      "effective period — which is the one-to-many relationship the spec describes.</p>")
    a("<table><tr><th>Question a buyer asks</th><th>What this file answers</th></tr>")
    a("<tr><td>Which model was that charge for?</td><td>The model is in "
      "<code>SkuPriceDescription</code>; developer, family and id are in "
      "<code>sku_price_details.json</code> for the SkuPriceDetails join.</td></tr>")
    a("<tr><td>What did it cost on the day we were billed?</td><td>Effective Start and Effective End "
      "on each record, from %d dated events since 8 Oct 2026.</td></tr>" % len(changes))
    a("<tr><td>Is input or output the expensive half?</td><td>Separate SKUs per direction, "
      "so output prices can be totalled on their own.</td></tr>")
    a("<tr><td>What changed after we signed?</td><td>%d SKUs repriced at least once, %d now "
      "above their first observed price and %d below.</td></tr>" % (multi, up, down))
    a("<tr><td>Can you trust every move as a repricing?</td><td>No — see below. %d of the "
      "reprice events are reversals, where a price snapped back to exactly its previous value on "
      "the next change. That pattern is catalogue churn, not a rate card change.</td></tr>" % rev)
    a("</table>")
    a("<h2>What this file does not do</h2><ul>")
    a("<li><b>Service provider is OpenRouter.</b> These are the list prices OpenRouter publishes "
      "for routing to these models. They are not each developer's own rate card, and they are not "
      "what a direct-billed enterprise pays.</li>")
    a("<li><b>No cache SKUs.</b> FOCUS 1.5 separates cached from uncached tokens. The catalogue we "
      "read does not publish cache-read or cache-write prices, so neither is invented here.</li>")
    a("<li><b>First records can have an empty Effective Start</b>, which the spec defines as "
      "\"earliest available\". We know the price before that point but not the date it began, "
      "because tracking started 8 Oct 2026.</li>")
    a("<li><b>No conformance claim.</b> The dataset is a preview: its requirements are not "
      "evaluated for conformance. This is an implementation to test the shape against, not a "
      "certified delivery.</li>")
    a("<li><b>No contracted or negotiated prices.</b> Everything is <code>UnitPriceType=List</code> "
      "with an empty Contract ID.</li>")
    a("<li><b>The log has churn in it, and the file shows the churn rather than hiding it.</b> "
      "%d SKUs contain %d reversals — a price moving and then returning to exactly its previous "
      "value on the next change. That is what a catalogue with several upstream providers behind "
      "one model slug looks like when a scraper takes whichever listing is first that day. The "
      "periods are real observations; not all of them are rate card changes. Percent-change claims "
      "built on this log should exclude reversals. Fixing it means reading per-provider endpoints "
      "instead of the model-level listing, which is the next version of this dataset.</li>"
      % (rev_sku, rev))
    a("</ul>")
    a("<h2>Why we published it</h2>")
    a("<p>FOCUS 1.5 says practitioners must keep successive snapshots to resolve older charges. "
      "Most will not have them. We have %d days of them, because the log was built to answer one "
      "question a day: what moved, and by how much. If you maintain a cost platform and want the "
      "daily diff pushed to you as FOCUS rows instead of polling this page, that is a paid feed — "
      "otherwise take the file, it is free to use and attribution is welcome but not required.</p>"
      % span)
    a("<p class=\"dim\">Generated %s from the OpenRouter public catalogue by AI Price Watch. "
      "Source spec: focus.finops.org, FOCUS 1.5 (ratified 3 Dec 2026, announced 10 Dec 2026). "
      "Questions: <a href=\"/\">the tracker</a>.</p>" % asof)
    a("</main></body></html>")
    (OUT / "index.html").write_text("\n".join(p))


def main():
    rows, details, changes, asof = build_rows()
    write_csv(rows)
    (OUT / "sku_price_details.json").write_text(json.dumps(
        {"as_of": asof,
         "note": "SkuId -> recommended FOCUS-defined SkuPriceDetails properties (Cost and Usage)",
         "properties": details}, indent=1))
    write_page(rows, changes, asof)
    print("focus: %d records, %d skus, snapshot %s"
          % (len(rows), len(details), asof))


if __name__ == "__main__":
    main()
