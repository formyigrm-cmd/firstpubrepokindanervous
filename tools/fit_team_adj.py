"""Fit data/team_adj.json (rating-point offset per team) so simulated W-L tracks the published 2025-26 records.
python3 tools/fit_team_adj.py [iterations] [gain]"""
import json, sys, os, subprocess, statistics as S
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from sim.season import Season
from concurrent.futures import ProcessPoolExecutor
def run_seed(x):
    L, seed = x; s = Season(L, seed=seed); s.advance_to_end(); return {a: s.rec[a]['w'] for a in L['teams']}
iters = int(sys.argv[1]) if len(sys.argv) > 1 else 5; gain = float(sys.argv[2]) if len(sys.argv) > 2 else .12
fp = os.path.join(ROOT, 'data/team_adj.json')
adj = json.load(open(fp)) if os.path.exists(fp) else {}
for it in range(iters):
    json.dump(adj, open(fp, 'w')); subprocess.run([sys.executable, os.path.join(ROOT, 'build_2k.py')], check=True, stdout=subprocess.DEVNULL)
    L = json.load(open(os.path.join(ROOT, 'data/league.json'))); diffs = {a: [] for a in L['teams']}
    with ProcessPoolExecutor(4) as ex:
        for res in ex.map(run_seed, [(L, 11 + it), (L, 41 + it), (L, 71 + it), (L, 101 + it)]):
            for a, t in L['teams'].items(): diffs[a].append(res[a] - int(t['record'].split('-')[0]))
    d = {a: S.mean(v) for a, v in diffs.items()}
    print('iter %d  MAE %.1f  max %.0f' % (it, S.mean(abs(x) for x in d.values()), max(abs(x) for x in d.values())), flush=True)
    for a in d: adj[a] = round(adj.get(a, 0.0) - gain * d[a], 2)
json.dump(adj, open(fp, 'w')); print(adj)
