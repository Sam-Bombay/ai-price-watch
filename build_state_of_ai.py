"""Builds /state-of-ai-2026/ — OpenRouter's '84% cheaper' claim, checked against our dated log.

Method: reconstruct every tracked model's list price on 2026-10-08 by reverting the
1,788 logged changes, keep only the 345 models priced on both 8 Oct and 8 Dec, and
compare. List prices on OpenRouter's public catalogue, no cache/batch discount.
"""
import json, statistics as st, os, csv, datetime

D0 = '2026-10-08'
ch = json.load(open('data/changes.json'))
latest = {m['id']: m for m in json.load(open('data/latest.json'))['models']}

listed_after = {c['id'] for c in ch if c['field'] == 'added' and c['date'] > D0}


def price_at(D):
    cur = {i: {'in': m.get('in'), 'out': m.get('out')} for i, m in latest.items()}
    for c in sorted([c for c in ch if c['date'] > D], key=lambda c: c['date'], reverse=True):
        i, f = c['id'], c['field']
        if i not in cur:
            continue
        if f == 'input':
            cur[i]['in'] = c['from']
        elif f == 'output':
            cur[i]['out'] = c['from']
        elif f == 'added':
            cur[i]['in'] = None
    return cur


old = price_at(D0)
new = {m['id']: m for m in latest.values()}
panel = [i for i in old if i in new and i not in listed_after
         and old[i].get('in') is not None and old[i].get('out') is not None
         and new[i].get('in') is not None and new[i].get('out') is not None]


def blend(m):
    return 0.8 * m['in'] + 0.2 * m['out']


rows = []
for i in panel:
    o, n = blend(old[i]), blend(new[i])
    if o > 0:
        rows.append({'id': i, 'name': new[i]['name'], 'old': o, 'new': n,
                     'pct': (n / o - 1) * 100})
rows.sort(key=lambda r: r['pct'])
pct = [r['pct'] for r in rows]

# agentic workload: 20 turns, 6k base context, +1.2k per turn, 800 answer/turn,
# 200 runs/day, 30 days, prompt re-sent every turn, no cache
in_m = (6000 * 20 + 1200 * sum(range(20)) + 20000) / 1e6 * 200 * 30
out_m = 800 * 20 / 1e6 * 200 * 30


def monthly(m):
    return m['in'] * in_m + m['out'] * out_m


for r in rows:
    r['m_old'] = monthly(old[r['id']])
    r['m_new'] = monthly(new[r['id']])

cuts = sum(1 for p in pct if p < 0)
rises = sum(1 for p in pct if p > 0)
flat = len(pct) - cuts - rises
m_med_old = st.median([r['m_old'] for r in rows])
m_med_new = st.median([r['m_new'] for r in rows])

# round trips: a price point cut, then later raised again
by = {}
for c in ch:
    if c['field'] in ('input', 'output'):
        by.setdefault(c['id'], []).append(c)
roundtrips = []
for i, evs in by.items():
    evs.sort(key=lambda c: c['date'])
    cut = None
    for c in evs:
        d = (c['to'] or 0) - (c['from'] or 0)
        if d < 0:
            cut = c
        elif d > 0 and cut and c['date'] > cut['date']:
            roundtrips.append({'name': c['name'], 'id': i, 'field': c['field'],
                               'start': cut['from'], 'low': cut['to'], 'now': c['to'],
                               'cut_on': cut['date'], 'up_on': c['date']})
            break

price_moves = sum(1 for c in ch if c['field'] in ('input', 'output'))
summary = {
    'as_of': '2026-12-08',
    'window': [D0, '2026-12-08'],
    'models_tracked': len(latest),
    'changes_logged': len(ch),
    'price_moves': price_moves,
    'listed': sum(1 for c in ch if c['field'] == 'added'),
    'retired': sum(1 for c in ch if c['field'] == 'retired'),
    'fixed_panel': len(rows),
    'panel_cuts': cuts, 'panel_rises': rises, 'panel_flat': flat,
    'median_pct': round(st.median(pct), 1),
    'mean_pct': round(st.mean(pct), 1),
    'share_changed': round(100 * (cuts + rises) / len(rows), 1),
    'agentic_median_old': round(m_med_old, 2),
    'agentic_median_new': round(m_med_new, 2),
    'agentic_median_pct': round((m_med_new / m_med_old - 1) * 100, 1),
    'roundtrips': len(roundtrips),
    'workload': {'runs_per_day': 200, 'turns': 20, 'in_m': round(in_m, 1), 'out_m': round(out_m, 1)},
}
os.makedirs('state-of-ai-2026', exist_ok=True)
json.dump(summary, open('state-of-ai-2026/summary.json', 'w'), indent=1)

with open('state-of-ai-2026/fixed-panel.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['id', 'name', 'blended_in_oct_usd_per_m', 'blended_in_dec_usd_per_m', 'pct_change',
                'agentic_month_oct_usd', 'agentic_month_dec_usd'])
    for r in rows:
        w.writerow([r['id'], r['name'], round(r['old'], 4), round(r['new'], 4), round(r['pct'], 1),
                    round(r['m_old'], 2), round(r['m_new'], 2)])

big_cuts, big_rises = rows[:6], rows[-6:][::-1]
print(json.dumps(summary, indent=1))
print('top cuts', [(r['name'], round(r['pct'], 1)) for r in big_cuts])
print('top rises', [(r['name'], round(r['pct'], 1)) for r in big_rises])
print('roundtrip sample', roundtrips[:3])
json.dump({'cuts': big_cuts, 'rises': big_rises, 'roundtrips': roundtrips[:8]},
          open('state-of-ai-2026/movers.json', 'w'), indent=1)
