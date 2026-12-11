"""Sim a season on data/league.json and compare W-L with each team's published 2025-26 record. python3 tools/season_compare.py [seed]"""
import json, sys, os, statistics as S
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim.season import Season
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 7
L = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data/league.json')))
s = Season(L, seed=seed); s.advance_to_end()
rows = []
for ab, t in L['teams'].items():
    rw = int(t['record'].split('-')[0]); sw = s.rec[ab]['w']; rows.append((ab, rw, sw, sw - rw, s.rec[ab]['pf'] / 82, s.rec[ab]['pa'] / 82))
rows.sort(key=lambda r: -r[1])
for r in rows: print('%-4s real %2d sim %2d diff %+3d  PF %.1f PA %.1f' % r)
rw = [r[1] for r in rows]; sw = [r[2] for r in rows]
mw, ms = S.mean(rw), S.mean(sw)
corr = sum((a - mw) * (b - ms) for a, b in zip(rw, sw)) / (sum((a - mw) ** 2 for a in rw) * sum((b - ms) ** 2 for b in sw)) ** .5
print('corr %.3f  MAE %.1f  lg PF %.1f' % (corr, S.mean(abs(r[3]) for r in rows), S.mean(r[4] for r in rows)))
json.dump({r[0]: r[3] for r in rows}, open('/tmp/diff_%d.json' % seed, 'w'))
