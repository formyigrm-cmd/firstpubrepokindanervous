"""Compare simulated per-game averages with each player's baseline (real 2026-27 YTD line / scouting estimate)."""
import json, sys, random, statistics as S
sys.path.insert(0, '/home/claude/nba-sim')
from sim.engine import Game
from sim.props import val
def run(L, n=900, seed=77, quiet=False):
    ab = list(L['teams']); rng = random.Random(seed); acc = {}
    for i in range(n):
        h, a = rng.sample(ab, 2); g = Game(L, h, a, seed=seed * 1000 + i); g.sim_all()
        for tm in g.sides.values():
            for p in tm.roster:
                if p.sec <= 0: continue
                d = acc.setdefault(p.id, dict(gp=0, min=0, pts=0, reb=0, ast=0, tov=0, stl=0, blk=0, tpm=0, fga=0))
                st = g.pstat(p); d['gp'] += 1; d['min'] += p.sec / 60
                for k in ('pts', 'reb', 'ast', 'tov', 'stl', 'blk', 'tpm', 'fga'): d[k] += st[k]
    return acc
def compare(L, acc, mingp=14, minb=15):
    rows = []
    for pid, d in acc.items():
        p = L['players'][pid]; ln = p.get('line'); 
        if not ln or not p.get('g') or (p.get('mpg') or 0) < minb or d['gp'] < mingp: continue
        g = d['gp']; sim = {k: d[k] / g for k in d}
        rows.append((p['name'], p['team'], p['mpg'], sim['min'], ln['pts'], sim['pts'], ln['reb'], sim['reb'], ln['ast'], sim['ast'], ln['tov'], sim['tov'], ln['stl'], sim['stl'], ln['blk'], sim['blk'], ln['tp'], sim['tpm']))
    return rows
if __name__ == '__main__':
    L = json.load(open('/home/claude/nba-sim/data/league.json')); n = int(sys.argv[1]) if len(sys.argv) > 1 else 900
    acc = run(L, n); rows = compare(L, acc)
    names = ['min', 'pts', 'reb', 'ast', 'tov', 'stl', 'blk', '3pm']
    print('players compared', len(rows))
    for j, nm in enumerate(names):
        b = [r[2 + 2 * j] for r in rows]; s = [r[3 + 2 * j] for r in rows]
        mae = S.mean(abs(x - y) for x, y in zip(b, s)); bias = S.mean(y - x for x, y in zip(b, s))
        top = sorted(rows, key=lambda r: -r[2 + 2 * j])[:10]; tb = S.mean(r[2 + 2 * j] for r in top); ts = S.mean(r[3 + 2 * j] for r in top)
        print('%-4s MAE %.2f bias %+.2f | top-10 baseline avg %.1f vs sim %.1f' % (nm, mae, bias, tb, ts))
    for nm in ('Shai Gilgeous-Alexander', 'Luka Dončić', 'Nasir Tolbert', 'Nikola Jokić', 'Cade Cunningham', 'Victor Wembanyama'):
        r = next((r for r in rows if r[0] == nm), None)
        if r: print('%-24s min %.1f/%.1f  pts %.1f/%.1f  reb %.1f/%.1f  ast %.1f/%.1f  tov %.1f/%.1f' % (r[0], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10], r[11]))
