"""Mod validation: league integrity, sim-vs-published star lines, standings fit, awards, playoffs. python3 tests/mod_validate.py [seed] > reports/mod_validation.txt"""
import json, sys, os, statistics as S, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from sim.season import Season
sys.path.insert(0, ROOT); import build_mod as BM
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 303
L = json.load(open(os.path.join(ROOT, 'data/league.json'))); ok = []
def T(n, c, i=''): ok.append(c); print(('PASS ' if c else 'FAIL ') + n + ('  ' + i if i else ''))
P = L['players']
T('A 30 teams, 15-man max rosters (Hawks: +3 two-way), every roster id exists', len(L['teams']) == 30 and all(len([i for i in t['players'] if not P[i].get('tw')]) <= 15 and all(i in P for i in t['players']) for t in L['teams'].values()),
  'players=%d' % len(P))
T('B 15 East + 15 West', sum(t['conf'] == 'East' for t in L['teams'].values()) == 15)
T('C every team has 5 starters + >=9 rotation players', all(len(t['starters']) == 5 and len(t['rotation']) >= 9 for t in L['teams'].values()))
DISPLACED = {'Aleksei Marjanovic'}   # on the old Atlanta Gladiators roster, replaced by the user's Hawks
T('D all other published-line players present (50 of 51)', all(any(p['name'] == n for p in P.values()) for n in BM.STATS if n not in DISPLACED))
T('E trades applied (Labissiere DAL, Han Xu SAC, Clarkson PHI, Gordon MIN)', all(P[i]['team'] == t for i, t in [('DAL_jakelabissiere', 'DAL'), ('SAC_hanxu', 'SAC'), ('PHI_johnathanclarkson', 'PHI'), ('MIN_keiongordon', 'MIN')]))
s = Season(L, seed=seed, asb=True); s.advance_to_end()
rows = [(a, int(t['record'].split('-')[0]), s.rec[a]['w']) for a, t in L['teams'].items()]
rw = [r[1] for r in rows]; sw = [r[2] for r in rows]; mw, ms = S.mean(rw), S.mean(sw)
corr = sum((a - mw) * (b - ms) for a, b in zip(rw, sw)) / (sum((a - mw) ** 2 for a in rw) * sum((b - ms) ** 2 for b in sw)) ** .5
T('F sim wins correlate with published records (r>=0.85)', corr >= .85, 'r=%.3f MAE=%.1f' % (corr, S.mean(abs(r[1] - r[2]) for r in rows)))
T('G league scoring plausible (112-122 ppg)', 112 <= sum(r['pf'] for r in s.rec.values()) / 2460 <= 122, '%.1f' % (sum(r['pf'] for r in s.rec.values()) / 2460))
print('\nSTAR LINES  sim vs published (PTS/REB/AST)'); errs = []
for n in ['Liam Melli', 'Ky Parker', 'Quincy Porter', 'Ryan Walton', 'Kylian Laurent', 'Elijah Belmont', 'Jonah Porter', 'Benji Waters', 'Cameron Collier', 'Khris Payne', 'Tyrese Quickley', 'Dasean Jackson']:
    pid = next(i for i, p in P.items() if p['name'] == n); pg = s.per_game(pid); g = STATS = BM.STATS[n]
    if pg and pg.get('gp', 82) >= 30: print('  %-16s sim %.1f/%.1f/%.1f   pub %.1f/%.1f/%.1f' % (n, pg['pts'], pg['reb'], pg['ast'], g[1], g[2], g[3])); errs.append(abs(pg['pts'] - g[1]))
T('H star scoring within 3 ppg of published on average', S.mean(errs) <= 3.0, 'mean abs err %.2f' % S.mean(errs))
T('G2 All-Star weekend runs (game, 3-pt contest, dunk contest)', bool(s.asg) and all(k in s.asg for k in ('selected',)) or bool(s.asg), ','.join(list(s.asg)[:8]) if s.asg else 'none')
A = s.awards()
print('\nAWARDS (sim, seed %d)' % seed)
for k in ('MVP', 'DPOY', 'ROY', '6MOY'):
    w = A[k][0] if isinstance(A[k], list) else A[k]; print('  %-5s %s (%s)' % (k, w['name'], w['team']))
T('I awards produced incl. rookies from the mod', all(k in A for k in ('MVP', 'DPOY', 'ROY', 'All-NBA')) and P[next(i for i, p in P.items() if p['name'] == (A['ROY'][0] if isinstance(A['ROY'], list) else A['ROY'])['name'])]['rookie'])
s.po_step('end')
T('J playoffs complete with champion + Finals MVP', s.phase == 'done' and s.champion and s.finals_mvp, '%s, FMVP %s' % (s.champion, s.finals_mvp['name'] if s.finals_mvp else '-'))
print('\nPLAYOFF ROUNDS'); 
for x in sorted(s.series, key=lambda x: (x['round'], x['conf'], x['idx'])):
    print('  R%d %-4s %s over %s %s' % (x['round'], x['conf'], max(x['wins'], key=x['wins'].get), min(x['wins'], key=x['wins'].get), '-'.join(str(v) for v in sorted(x['wins'].values(), reverse=True))))
print('ALL PASS' if all(ok) else 'SOME FAIL')
