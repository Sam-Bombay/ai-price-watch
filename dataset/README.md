---
license: cc-by-4.0
language:
  - en
tags:
  - ai
  - pricing
  - llm
  - economics
pretty_name: AI Model Price Changes
size_categories:
  - n<1K
---

# AI Model Price Changes

A daily log of retail price changes across the AI model market, derived from the public
[OpenRouter](https://openrouter.ai) model catalogue. One row per price event: which model,
which field, the price before, the price after.

Maintained by Sam Bombay / Noir & Co. Live view: https://ai-price-watch-beta.vercel.app

## What is in it

- `changes.csv` - every logged change: `date, model_id, model_name, field, price_from, price_to, pct_change`.
  `field` is `input`, `output`, `added` (new model) or `retired` (withdrawn).
  All prices are USD per 1,000,000 tokens.
- `prices.csv` - the current snapshot: input and output price and context window per model.

Coverage: **2521 events** across **490 models**, 2026-10-08 to 2027-01-01.
Of 2148 comparable price events, **1077 are cuts and 1070 are rises**.

## Why it is useful

AI list prices are not stable, and they do not all move in one direction. In this log the
same model routinely falls more than 20 percent and climbs straight back, while other models
are retired without notice. Anyone modelling AI unit economics, writing about AI costs, or
auditing a vendor invoice needs the dated record rather than today's rate card.

## Put it to work

Three calculators built on this same log, no signup, no cost:

- **What one engineer's coding bill should be** — https://ai-price-watch-beta.vercel.app/seatcost — enter your per-seat AI
  spend and see the same token volume priced against today's Claude, GLM, DeepSeek and Qwen
  rates, with the tier caveat stated rather than buried. This is the page to open if your
  team's Claude Code bill was questioned this week.
- **Self-host or keep paying per token** — https://ai-price-watch-beta.vercel.app/selfhost — the break-even against published
  GPU rental, with the throughput assumption shown as a slider instead of asserted.
- **Has your bill been re-bid since the cuts?** — https://ai-price-watch-beta.vercel.app/repricing — generates the re-bid
  email from the change log, dated.
- **One page per model** — https://ai-price-watch-beta.vercel.app/models — every model id in this dataset has its own dated
  price-history page (current list price, every logged move, the fixed-month bill on that
  model). Use it to check a single row of the CSV without loading the file.

Context, 03 Nov 2026: Revolut said at AI Engineer NYC that moving most coding inference to
self-hosted GLM cut its AI coding costs roughly 90 percent, across about 2,000 engineers, and
that its own figures were about a tenth of commercial alternatives. That claim is theirs, not
measured here. What this dataset adds is the dated record needed to check whether a vendor's
price actually moved when they said it did.

## Who actually serves the model

`provider-routes.json` is a second, separate file: for every priced model, the providers
currently listed as serving it, with each route's price and 30-minute uptime — read from
OpenRouter's public per-model endpoints API on the same run. 462 models, 88
distinct providers. It exists because a model's list price is the average of several routes,
and which provider answers a request is decided at request time, not by the model name.

On 22 November 2026 OpenRouter off-boarded three inference providers and removed 125 endpoints
from zero-data-retention eligibility after Dragos reported prompt leakage at inference
providers; Together said requests from June and July 2026 were affected. The list of 125 was
never published, and no public endpoint exposes a per-route retention flag, so this file maps
exposure, not compliance. Live version and the caveats in full: https://ai-price-watch-beta.vercel.app/datapath

## Method and limits

- Source: the public OpenRouter model catalogue, fetched once a day.
- A change is logged when a model ID's `input` or `output` price differs from the previous
  fetch. New and retired model IDs are logged as `added` / `retired`.
- Prices are retail list prices in USD per 1M tokens. They are not invoice prices; discounts,
  committed-volume rates and enterprise agreements are not visible here.
- Catalogue aliases (for example a `Latest` pointer) are separate rows from the models they
  point at, and can move independently.
- Dated from the first fetch, not from a vendor announcement. A change logged on date D means
  the difference was observed on D.

## Licensed feed

This snapshot is free under CC BY 4.0 with attribution, refreshed once a day. If you need
the log delivered daily as a change-only diff, with a licence to republish it inside a paying
product, that is the licensed feed at $500/month — terms and a sample slice on https://ai-price-watch-beta.vercel.app/dataset.
No obligation: the free files here are the whole public record.

## Citation

> Bombay, S. (2026). AI Model Price Changes [Data set]. https://ai-price-watch-beta.vercel.app
