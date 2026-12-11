#!/usr/bin/env python3
"""Apply a BBGM save's real per-game stats as the new baselines for the GM Lab league.

usage: python3 tools/apply_bbgm.py SAVE.json[.gz] [season] [K]

For every GM Lab player found in the save (matched by name) the 2026-27 BBGM regular-season per-game line replaces the
2K-translated line, weighted by sample size: w = gp / (gp + K)  (K=3 by default), blended on per-36 rates, with minutes
blended the same way. Ratings and tendencies are then re-derived from the new line with the same build_data.derive used by
build_2k.py, so the ratings follow the stats. The 2K sheet OVR, badges, archetype and team are untouched. BBGM trades and
BBGM team records are ignored. Run tools/calibrate_players.py afterwards so the engine reproduces the new baselines.
"""
import gzip, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import build_2k as B2
BD = B2.BD

def norm(s): return re.sub(r'[^a-z]', '', s.lower())

def per_game(save, season):
    out = {}
    for p in save['players']:
        rows = [s for s in p.get('stats', []) if s['season'] == season and not s.get('playoffs')]
        gp = sum(s['gp'] for s in rows)
        if not gp: continue
        T = lambda k: sum(s.get(k, 0) for s in rows)
        out[norm(p['firstName'] + p['lastName'])] = dict(gp=gp, mpg=T('min') / gp, pts=T('pts') / gp, reb=(T('orb') + T('drb')) / gp, ast=T('ast') / gp,
            stl=T('stl') / gp, blk=T('blk') / gp, tov=T('tov') / gp, fg=T('fg') / gp, fga=T('fga') / gp, tp=T('tp') / gp, tpa=T('tpa') / gp, ft=T('ft') / gp, fta=T('fta') / gp)
    return out

KEYS = ['pts', 'reb', 'ast', 'stl', 'blk', 'tov', 'fg', 'fga', 'tp', 'tpa', 'ft', 'fta']

def main():
    path = sys.argv[1]; season = int(sys.argv[2]) if len(sys.argv) > 2 else 2027; K = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
    save = json.load(gzip.open(path, 'rt') if path.endswith('.gz') else open(path))
    bb = per_game(save, season)
    lp = os.path.join(ROOT, 'data/league.json'); L = json.load(open(lp)); hit = 0; miss = []
    for pid, p in L['players'].items():
        b = bb.get(norm(p['name']))
        if not b or b['mpg'] < 1: miss.append(p['name']); continue
        w = b['gp'] / (b['gp'] + K); old = p['line']; om = max(p['mpg'], 1)
        mpg = w * b['mpg'] + (1 - w) * p['mpg']
        line = {}
        for k in KEYS:
            r36 = w * b[k] / max(b['mpg'], 1) * 36 + (1 - w) * old[k] / om * 36
            line[k] = r36 * mpg / 36
        line['fg'] = min(line['fg'], line['fga']); line['tp'] = min(line['tp'], line['tpa'], line['fg']); line['ft'] = min(line['ft'], line['fta'])
        ht = p['ht']; row = [p['name'], p['num'], p['pos'], '%d-%d' % (ht // 12, ht % 12), str(p['wt']), str(p['age']), '', '70', B2.f(mpg)] + [B2.f(line[k], 2) for k in KEYS]
        n = BD.derive(p['name'], p['team'], row)
        dlt = B2.ADJ.get(p['team'], 0.0)
        if dlt:
            for k in B2.ADJ_KEYS: n['ratings'][k] = int(round(B2.clamp(n['ratings'][k] + dlt, 25, 99)))
        p['ratings'] = n['ratings']; p['tend'] = n['tend']; p['role'] = n.get('role', p.get('role')); p['tmin'] = n.get('tmin', p.get('tmin'))
        p['line'] = {k: round(v, 3) for k, v in line.items()}; p['mpg'] = round(mpg, 1); p['ovr_line'] = n['ovr']
        p['bbgm'] = dict(gp=b['gp'], w=round(w, 3), mpg=round(b['mpg'], 1), pts=round(b['pts'], 1), reb=round(b['reb'], 1), ast=round(b['ast'], 1))
        p['stats_src'] = 'BBGM save %d (%d GP, weight %.2f) blended with the 2K-translated prior' % (season, b['gp'], w)
        p['flags'] = [f for f in p.get('flags', []) if 'translated' not in f] + ['baseline = BBGM %d per-game stats over %d GP' % (season, b['gp'])]
        hit += 1
    # rotation minutes (tmin), starters, rotation order and team identity all come from the player lines, so rebuild them exactly as build_2k does
    for ab, t in L['teams'].items():
        pls = [L['players'][i] for i in t['players']]
        nt = BD.finish_team(ab, {k: t[k] for k in ('name', 'city', 'nick', 'color', 'conf')}, pls, t.get('coach', ''), t.get('record', ''), 99.0, None, None)
        for k in ('starters', 'rotation', 'identity'): t[k] = nt[k]
    L['meta']['note'] = (L['meta'].get('note', '') + ' | Baselines/ratings updated from the user\'s BBGM %d save (per-game, sample-weighted).' % season).strip(' |')
    json.dump(L, open(lp, 'w'), ensure_ascii=False, indent=1)
    print('updated', hit, 'unmatched', len(miss), miss[:10])

if __name__ == '__main__':
    main()
