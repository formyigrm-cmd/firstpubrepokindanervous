#!/usr/bin/env python3
"""Store each team's pace target (possessions per 48) from a BBGM save, so the engine's pace and shot volume match the stat lines.
usage: python3 tools/set_pace.py SAVE.json[.gz]   (then tools/calibrate_players.py). Team values are shrunk halfway to the league mean."""
import gzip, json, os, statistics as S, sys, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1]; sv = json.load(gzip.open(path, 'rt') if path.endswith('.gz') else open(path))
ab = {t['tid']: t['abbrev'] for t in sv['teams']}; MAP = {'PHO': 'PHX', 'SA': 'SAS', 'NOL': 'NOP'}
P = collections.defaultdict(list); allp = []
for g in sv['games']:
    if g.get('playoffs'): continue
    pos = []
    for tm in g['teams']:
        f = lambda k: sum(p.get(k, 0) for p in tm['players']); pos.append(f('fga') + .44 * f('fta') + f('tov') - f('orb'))
    mins = sum(p.get('min', 0) for p in g['teams'][0]['players']) / 5.0
    if not mins: continue
    pace = 48.0 * (sum(pos) / 2) / mins; allp.append(pace)
    for tm in g['teams']: P[MAP.get(ab[tm['tid']], ab[tm['tid']])].append(pace)
lg = S.mean(allp); lp = os.path.join(ROOT, 'data/league.json'); L = json.load(open(lp))
for a, t in L['teams'].items():
    if a in P: t['pace_target'] = round(lg + .5 * (S.mean(P[a]) - lg), 2)
json.dump(L, open(lp, 'w'), ensure_ascii=False, indent=1); print('league pace %.1f; set for %d teams' % (lg, sum(1 for t in L['teams'].values() if 'pace_target' in t)))
