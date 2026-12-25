#!/bin/bash
# Daily upkeep for AI Price Watch: snapshot the market, log changes, publish.
# Silent on quiet days. Pings Sam only when a price moved hard (>=10%), because that is the
# moment the page has something worth telling him.
#
# ORDER MATTERS (fixed 15 Dec 2026): every page must be BUILT before `vercel --prod` runs,
# otherwise the canonical host serves yesterday's tree. Observed 15 Dec: digest/2026-12-15/
# returned 404 on ai-price-watch-beta.vercel.app while the GitHub mirror served it 200, and
# the sitemap+IndexNow push submitted that 404 URL. Builds → deploy → verify → sitemap → mirror.
set -uo pipefail
cd /Users/sambombay/money-ideas/tracker || exit 1
PY=/usr/bin/python3

BEFORE=$(cat data/changes.json 2>/dev/null | wc -c | tr -d ' ')
OUT=$("$PY" ./fetch_prices.py) || { echo "price fetch failed: $OUT"; exit 1; }
AFTER=$(cat data/changes.json | wc -c | tr -d ' ')
# run log: without this, a missing day looks exactly like a quiet day (the 25 Nov gap, 26 Nov 2026)
echo "$(date +%F) fetched=$(echo "$OUT" | head -1) changes_bytes=$BEFORE->$AFTER" >> data/runs.log

if [ "$BEFORE" != "$AFTER" ]; then
  git add -A data >/dev/null 2>&1
  git -c user.email=sambombayoffice@gmail.com -c user.name="Sam Bombay" \
      commit -q -m "prices: $(date +%Y-%m-%d)" >/dev/null 2>&1
  git push -q origin main >/dev/null 2>&1 || echo "push failed (page may lag)"
fi

# ---- 1. BUILD EVERYTHING FIRST -------------------------------------------------
# one dated page per day of the log — each citable on its own URL, so a buyer, a
# journalist or an agent crawling "what changed on this date" has a stable address.
"$PY" ./build_digest.py >/dev/null 2>&1 || echo "digest build failed"

# the week in model prices: one dated issue per week ending Saturday (first issue 19 Dec 2026)
"$PY" ./build_week.py >/dev/null 2>&1 || echo "week build failed"

# rebuild the CFO benchmark from today's prices
"$PY" ./build_benchmark.py >/dev/null 2>&1 || echo "benchmark build failed"

# the MSP wholesale terms page: keeps the live counts and the "moves today" line honest
"$PY" ./build_msp_resell.py >/dev/null 2>&1 || echo "msp resell build failed"

# re-derive today's published column from today's log, if one exists for today
[ -f "column/$(date +%Y-%m-%d)/index.html" ] && { "$PY" ./build_column.py >/dev/null 2>&1 || echo "column build failed"; }

# the partner-side assessment worksheet, rebuilt from today's prices
"$PY" ./build_finops.py >/dev/null 2>&1 || echo "finops build failed"

# the log in FOCUS 1.5 SKU Price shape (preview) — the FinOps standard's new price dataset,
# with effective periods reconstructed from the dated events. Added 16 Dec 2026.
"$PY" ./build_focus.py >/dev/null 2>&1 || echo "focus build failed"

# the self-host vs pay-per-token break-even, recomputed from today's prices
"$PY" ./build_selfhost.py >/dev/null 2>&1 || echo "selfhost build failed"

# which provider actually serves each model, read from OpenRouter's per-model API, and the
# data-path page that checks those routes against published leak reports
"$PY" ./fetch_routes.py >/dev/null 2>&1 || echo "route fetch failed"
"$PY" ./build_datapath.py >/dev/null 2>&1 || echo "datapath build failed"
"$PY" ./build_zdr.py >/dev/null 2>&1 || echo "zdr build failed"

# /claude-rates: what the dated log says about Anthropic's list prices, built for the
# "Don't Pay Claude API Rates" thread (HN front page, 20 Dec)
"$PY" ./build_claude.py >/dev/null 2>&1 || echo "claude rates build failed"

# /leaving-claude: the leavers' swap sheet — same workload priced on non-Anthropic models,
# with provider routes. Built 21 Dec on the Anthropic research-safeguard backlash.
"$PY" ./build_exit.py >/dev/null 2>&1 || echo "exit build failed"

# /moved-to: the thread's answers, counted and priced — what people leaving Claude Code say they
# moved to, from the 22 Dec Ask HN (id 51002896). Built 22 Dec 2026.
"$PY" ./build_movedto.py >/dev/null 2>&1 || echo "moved-to build failed"

# /schema-bill: what Claude 5.6 bills for structured outputs that don't match the schema —
# billed failed responses, unreturned output tokens. Built 23 Dec 2026 on Anthropic's docs.
"$PY" ./build_schema.py >/dev/null 2>&1 || echo "schema-bill build failed"

# /lockout: what one vendor's account decision costs, and what a second lane costs at today's
# list prices. Built 25 Dec 2026 on the 24 Dec account-lockout report (HN 51043481).
"$PY" ./build_lockout.py >/dev/null 2>&1 || echo "lockout build failed"

# /model/<slug>/ + /models/: one dated price-history page per model id in the log.
# The long-tail layer — every model is a landing page for its own price searches.
# Built 24 Dec 2026.
"$PY" ./build_models.py >/dev/null 2>&1 || echo "models build failed"

# refresh the RSS feed from the briefs, so the feed is never staler than the page
"$PY" ./gen_feed.py >/dev/null 2>&1 || echo "feed generation failed"

# the log as a citable public dataset (Hugging Face). Distribution without asking anyone
# to click: analysts, newsletter writers and tooling authors can cite and re-publish it.
"$PY" ./build_dataset.py >/dev/null 2>&1 || echo "dataset build failed"
# the $500/month feed page (/dataset/) is generated from the same log, so its numbers can
# never freeze at an old date again (it sat on 11 Dec numbers for 13 days). 24 Dec 2026.
"$PY" ./build_datasetpage.py >/dev/null 2>&1 || echo "dataset page build failed"
HFTOK=$(osascript -e 'tell application "Notes" to get body of note "API"' 2>/dev/null \
        | sed 's/<[^>]*>//g' | grep -o "hf_[A-Za-z0-9]\{20,\}" | head -1)
if [ -n "${HFTOK:-}" ] && command -v hf >/dev/null 2>&1; then
  HF_TOKEN="$HFTOK" hf upload sambombay/ai-model-price-changes dataset --repo-type dataset \
    >/dev/null 2>&1 && echo "dataset published" || echo "dataset upload failed"
fi

# daily model-file watch: read the chat template of every GGUF repo published this week
"$PY" ./gguf_watch.py >> data/runs.log 2>&1 || echo "gguf watch failed"

# ---- 2. DEPLOY THE BUILT TREE --------------------------------------------------
# git push alone does NOT deploy this project — it needs an explicit prod deploy.
# Verified 13 Oct 2026: pushes sat unbuilt and the live page was a day stale until this ran.
if command -v vercel >/dev/null 2>&1; then
  vercel --prod --yes >/dev/null 2>&1 && echo "deployed" || echo "deploy failed (page may lag)"
fi

# ---- 3. VERIFY THE NEW DATED PAGE IS ACTUALLY LIVE -----------------------------
TODAY=$(date +%F)
for i in 1 2 3 4 5 6; do
  CODE=$(curl -s -o /dev/null -w '%{http_code}' "https://ai-price-watch-beta.vercel.app/digest/$TODAY/")
  [ "$CODE" = "200" ] && break
  sleep 15
done
echo "$TODAY canonical_digest=$CODE" >> data/runs.log

# ---- 4. MAKE IT FINDABLE (only after it is live) -------------------------------
# Publishing was never the gap; discovery was (0 repo views measured Oct 2026, no sitemap
# until 13 Dec 2026). Never submit a URL that 404s at submission time.
"$PY" ./sitemap_indexnow.py --push 2>&1 | tail -1 | sed "s/^/$(date +%F) /" >> data/runs.log

# ---- 5. MIRROR ----------------------------------------------------------------
# second home: free GitHub Pages mirror, so the funnel survives any Vercel billing lapse
./publish_gh_pages.sh >/dev/null 2>&1 && echo "pages mirrored" || echo "pages mirror failed"

BIG=$("$PY" - <<'PY'
import json, datetime
d = json.load(open('/Users/sambombay/money-ideas/tracker/data/changes.json'))
today = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
big = [c for c in d if c['date'] == today and c.get('field') == 'output' and (c.get('pct') or 0) <= -10]
for c in big[:5]:
    print(f"{c['name']} {c['field']} {c['from']} -> {c['to']} ({c['pct']}%)")
print(len(big))
PY
)
COUNT=$(echo "$BIG" | tail -1)
LINES=$(echo "$BIG" | sed '$d')
echo "logged changes: $(echo "$OUT" | head -1)"

if [ "${COUNT:-0}" -gt 0 ]; then
  /Users/sambombay/money-ideas/send_tg.py "AI Price Watch — big move today

$LINES

Full log: https://ai-price-watch-beta.vercel.app" >/dev/null 2>&1 && echo "pinged (${COUNT} big cuts)"
fi
