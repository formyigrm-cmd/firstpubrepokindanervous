"""Measure each player's natural engine FGA/36 (usage system OFF) against his baseline line, and write data/usage_cal.json.
Run: python3 tools_usage_cal.py [seasons]   (a few seasons are averaged, rho = engine FGA per 36 / baseline FGA per 36)"""
import json, sys, os, tempfile
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
import sim.gm as G
BASE = json.load(open(os.path.join(ROOT, 'data', 'league.json')))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
acc = {}; tf = []; 
for seed in range(N):
    G.SAVE_DIR = tempfile.mkdtemp()
    c = G.Career.create(1, BASE, sorted(BASE['teams'])[0], seasons=2, seed=100 + seed); c.L['meta']['usage'] = False
    c.S.advance_to_end()
    P = c.L['players']
    tg = {}
    for pid, s in c.S.pst.items():
        p = P.get(pid)
        if not p or s['gp'] < 20 or s['sec'] < 20 * 600: continue
        ln = p.get('line') or {}
        if not ln.get('fga') or not p.get('mpg'): continue
        eng = s['fga'] * 2160.0 / s['sec']; real = ln['fga'] / p['mpg'] * 36.0
        a = acc.setdefault(pid, [0.0, 0.0]); a[0] += eng; a[1] += real
    tf.append(sum(s['fga'] for s in c.S.pst.values()) / (len(c.L['teams']) * 82.0))
rho = {pid: round(a[0] / a[1], 3) for pid, a in acc.items() if a[1] > 0}
tot_eng = sum(a[0] for a in acc.values()); tot_real = sum(a[1] for a in acc.values())
print('players', len(rho), 'mean rho', round(sum(rho.values()) / len(rho), 3), 'agg', round(tot_eng / tot_real, 3), 'team FGA/game ~', [round(x, 1) for x in tf])
json.dump(dict(rho=rho, team_fga=round(sum(tf) / len(tf), 2)), open(os.path.join(ROOT, 'data', 'usage_cal.json'), 'w'))
