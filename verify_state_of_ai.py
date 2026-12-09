import json, statistics as st

ch = json.load(open('data/changes.json'))
latest = {m['id']: m for m in json.load(open('data/latest.json'))['models']}

# placeholders: models listed after 8 Oct
listed_after = {c['id'] for c in ch if c['field'] == 'added' and c['date'] > '2026-10-08'}
retired = {c['id'] for c in ch if c['field'] == 'retired'}

def price_at(D):
    """dict id -> {in,out} reconstructed at date D (start of day)."""
    cur = {i: {'in': m.get('in'), 'out': m.get('out')} for i, m in latest.items()}
    # revert every change that happened after D, newest first
    for c in sorted([c for c in ch if c['date'] > D], key=lambda c: c['date'], reverse=True):
        i, f = c['id'], c['field']
        if i not in cur:
            continue
        if f in ('input', 'output'):
            cur[i][f.replace('input','in').replace('output','out')] = c['from']
        elif f == 'added':
            cur[i]['in'] = None
    return cur

old = price_at('2026-10-08')

def panel(src):
    return {i: v for i, v in src.items() if v.get('in') is not None and v.get('out') is not None}

p_old, p_new = panel(old), {m['id']: m for m in latest.values() if m.get('in') is not None and m.get('out') is not None}
both = sorted(set(p_old) & set(p_new))
# exclude models listed after 8 Oct so the panel is truly fixed
both = [i for i in both if i not in listed_after]

def blend(m):
    # 4:1 input:output on a plain chat workload
    return 0.8 * m['in'] + 0.2 * m['out']

pct = [(blend(p_new[i]) / blend(p_old[i]) - 1) * 100 for i in both if blend(p_old[i]) > 0]
pct.sort()

print('fixed panel models:', len(both))
print('median blended change pct: %.1f' % st.median(pct))
print('mean: %.1f  p10: %.1f  p90: %.1f' % (st.mean(pct), pct[int(.1*len(pct))], pct[int(.9*len(pct))]))
print('cut: %d  rise: %d  flat: %d' % (sum(1 for p in pct if p < 0), sum(1 for p in pct if p > 0), sum(1 for p in pct if p == 0)))

# agentic workload: 20 turns, 6000 base ctx, +1200/turn, 800 answer/turn, 200 runs/day, 30 days
in_m = (6000*20 + 1200*sum(range(20)) + 20000)/1e6 * 200 * 30   # prompt re-sent each turn (no cache)
out_m = 800*20/1e6 * 200 * 30

def monthly(m, in_m=in_m, out_m=out_m):
    return m['in']*in_m + m['out']*out_m

for label, src in (('8 Oct', p_old), ('8 Dec', p_new)):
    vals = sorted(monthly(src[i]) for i in both if i in src)
    print(label, 'cheapest %.2f median %.2f p90 %.2f dearest %.2f' % (vals[0], st.median(vals), vals[int(.9*len(vals))], vals[-1]))

# named movers: biggest blended changes over the window on the fixed panel
movers = sorted(both, key=lambda i: (blend(p_new[i])/blend(p_old[i]) - 1))
print('\nTOP CUTS')
for i in movers[:5]:
    print('  %-40s %6.2f -> %6.2f  %+.1f%%' % (p_new[i]['name'][:40], blend(p_old[i]), blend(p_new[i]), (blend(p_new[i])/blend(p_old[i])-1)*100))
print('\nTOP RISES')
for i in movers[-5:]:
    print('  %-40s %6.2f -> %6.2f  %+.1f%%' % (p_new[i]['name'][:40], blend(p_old[i]), blend(p_new[i]), (blend(p_new[i])/blend(p_old[i])-1)*100))

# round trips: model with a cut and a later rise in the window
by = {}
for c in ch:
    if c['field'] in ('input', 'output'):
        by.setdefault(c['id'], []).append(c)
rt = []
for i, evs in by.items():
    evs.sort(key=lambda c: c['date'])
    seen_cut = False
    for c in evs:
        d = (c['to'] or 0) - (c['from'] or 0)
        if d < 0: seen_cut = True
        elif d > 0 and seen_cut:
            rt.append((i, c['from'], c['to']))
            break
print('\nround trips (cut then later rise):', len(rt))
print('total changes', len(ch), 'price moves', sum(1 for c in ch if c['field'] in ('input','output')))
print('agentic input M/mo %.0f output M/mo %.0f' % (in_m, out_m))
print('listed after 8 Oct:', len(listed_after), 'retired:', len(retired))
