"""Fit per-player calibration multipliers so the simulation reproduces each player's BASELINE line (real 2026-27 YTD stats, or the
scouting-report estimate for the Hawks) and each team's real pace.  Writes data/cal.json and merges it into data/league.json.
Run:  python3 tools/calibrate_players.py [iterations] [games_per_iteration]"""
import json, sys, random, statistics as S, time, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim.engine import Game
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_RATE = float(os.environ.get('OUT_RATE', .055))
KEYS = ['mn', 'ug', 'ag', 'tv', 'rb', 'sl', 'bk', 'r3c']
LIM = dict(mn=(.25, 1.5), ug=(.02, 24.0), ag=(.25, 90.0), tv=(.25, 3.0), rb=(.3, 3.5), sl=(.3, 3.5), bk=(.2, 4.0), r3c=(.4, 1.8))
def clamp(x, lo, hi): return max(lo, min(hi, x))
def real_pace(L):
    out = {}
    for ab in L['teams']:
        fp = os.path.join(ROOT, 'data', 'rawtxt', ab + '.txt'); v = 99.0
        try:
            h = open(fp).read().split('\n')[0].split('|'); v = float(h[3]) if h[3] not in ('?', '') else 99.0
        except Exception: pass
        out[ab] = L['teams'][ab].get('pace_target', v)
    return out
def simulate(L, n, seed):
    ab = list(L['teams']); rng = random.Random(seed); acc = {}; pace = {a: [0.0, 0.0] for a in ab}
    for i in range(n):
        h, a = rng.sample(ab, 2)
        # a real season is not played at full strength: about 5-6% of players are out on any night, and teammates soak up their minutes.
        # Baselines already contain that, so the fit is made under the same conditions (random absences) rather than with everyone healthy.
        unav = set()
        for t in (h, a):
            out = [pid for pid in L['teams'][t]['players'] if rng.random() < OUT_RATE]
            unav.update(out[:2])                                  # at most two out per team, so a lineup always exists
        g = Game(L, h, a, seed=seed * 7919 + i, opts=dict(unavailable=unav) if unav else None); g.sim_all()
        mins = sum(p.sec for p in g.sides['H'].roster) / 60.0 / 5.0
        poss = g.tposs['H'] + g.tposs['A']
        for sd, t in (('H', h), ('A', a)): pace[t][0] += 48.0 * (poss / 2.0) / mins; pace[t][1] += 1
        for tm in g.sides.values():
            for p in tm.roster:
                if p.sec <= 0: continue
                d = acc.setdefault(p.id, dict(gp=0, min=0.0, pts=0, reb=0, ast=0, tov=0, stl=0, blk=0, fga=0, tpm=0, tpa=0, fgm=0))
                st = g.pstat(p); d['gp'] += 1; d['min'] += p.sec / 60.0
                for k in ('pts', 'reb', 'ast', 'tov', 'stl', 'blk', 'fga', 'tpm', 'tpa', 'fgm'): d[k] += st[k]
    return acc, {a: v[0] / v[1] for a, v in pace.items() if v[1]}
def simulate_seasons(L, n, seed):
    """season-level measurement: whole 82-game seasons with injuries, back-to-backs and ripple minutes, per game PLAYED (how a baseline is quoted)"""
    from sim.season import Season
    acc = {}
    for k in range(n):
        S_ = Season(L, seed * 31 + k, 82, 'ATL', None, asb=True); S_.advance(len(S_.sched))
        for pid, s in S_.pst.items():
            if not s['gp']: continue
            d = acc.setdefault(pid, dict(gp=0, min=0.0, pts=0, reb=0, ast=0, tov=0, stl=0, blk=0, fga=0, tpm=0, tpa=0, fgm=0))
            d['gp'] += s['gp']; d['min'] += s['sec'] / 60.0
            for kk, v in (('pts', s['pts']), ('reb', s['orb'] + s['drb']), ('ast', s['ast']), ('tov', s['tov']), ('stl', s['stl']), ('blk', s['blk']), ('fga', s['fga']), ('tpm', s['tpm']), ('tpa', s['tpa']), ('fgm', s['fgm'])): d[kk] += v
    for p in L['players'].values(): p.pop('hot', None)
    return acc, {}


def main(iters=6, n=1500):
    L = json.load(open(os.path.join(ROOT, 'data', 'league.json'))); rp = real_pace(L)
    cal = {pid: ({} if os.environ.get('RESET') else dict(p.get('cal') or {})) for pid, p in L['players'].items()}
    if os.environ.get('RESETEF'):
        for c in cal.values(): c['ef'] = 0.0; c['e3'] = 0.0
    for t in L['teams'].values(): t.setdefault('pace_cal', 1.0)
    targets = {pid: p for pid, p in L['players'].items() if p.get('line') and p.get('g') and (p.get('mpg') or 0) >= 6}
    for it in range(iters):
        t0 = time.time(); acc, pace = (simulate_seasons(L, n, 200 + it) if os.environ.get('MODE') == 'season' else simulate(L, n, 100 + it))
        err = {k: [] for k in ('min', 'pts', 'reb', 'ast', 'tov')}; ev = {k: [] for k in ('fga', 'tpa', 'fg', 'tp')}
        for pid, p in targets.items():
            d = acc.get(pid); ln = p['line']
            if not d or d['gp'] < 12: continue
            g = d['gp']; mn = d['min'] / g; sim = {k: d[k] / g for k in d}; c = cal[pid]
            bm = p['mpg']; SEAS = os.environ.get('MODE') == 'season'
            bmr = 1.0 if SEAS else bm; mnr = 1.0 if SEAS else None     # season mode fits per-GAME totals (what a baseline is), minutes are left alone
            if ln['fga'] >= 6: ev['fga'].append(abs(sim['fga'] - ln['fga'])); ev['tpa'].append(abs(sim['tpa'] - ln['tpa'])); ev['fg'].append(abs(100 * d['fgm'] / max(d['fga'], 1) - 100 * ln['fg'] / ln['fga'])); ev['tp'].append(abs(100 * d['tpm'] / max(d['tpa'], 1) - 100 * ln['tp'] / max(ln['tpa'], .1)))
            err['min'].append(abs(mn - bm)); err['pts'].append(abs(sim['pts'] - ln['pts'])); err['reb'].append(abs(sim['reb'] - ln['reb'])); err['ast'].append(abs(sim['ast'] - ln['ast'])); err['tov'].append(abs(sim['tov'] - ln['tov']))
            def upd(key, base_rate, sim_rate, pw=.85, floor=.02):
                cur = c.get(key, 1.0); r = (base_rate + floor) / (sim_rate + floor)
                c[key] = clamp(cur * r ** (pw * (.5 if SEAS else 1.0)), *LIM[key])
            if not SEAS: upd('mn', bm, mn, .9, .5)
            # usage (shot volume) is fitted to the baseline's SHOT COUNT, not its points: a man must not take extra shots to make up for being a worse shooter than his line
            if ln['fga'] >= 1.5: upd('ug', ln['fga'] / bmr, sim['fga'] / (mnr or max(mn, 1)), .9, .02)
            else: upd('ug', ln['pts'] * 0.96 / bmr, sim['pts'] / (mnr or max(mn, 1)), .9, .02)
            upd('ag', ln['ast'] / bmr, sim['ast'] / (mnr or max(mn, 1)), .9, .01)
            upd('tv', ln['tov'] / bmr, sim['tov'] / (mnr or max(mn, 1)), .8, .01)
            upd('rb', ln['reb'] / bmr, sim['reb'] / (mnr or max(mn, 1)), .9, .02)
            upd('sl', ln['stl'] / bmr, sim['stl'] / (mnr or max(mn, 1)), .8, .005)
            upd('bk', ln['blk'] / bmr, sim['blk'] / (mnr or max(mn, 1)), .8, .005)
            # three-point share of his shots follows his line (r3c scales the tendency)
            if ln['fga'] >= 3 and sim['fga'] > 1: c['r3c'] = clamp(c.get('r3c', 1.0) * ((ln['tpa'] / ln['fga'] + .03) / (sim['tpa'] / sim['fga'] + .03)) ** .8, *LIM['r3c'])
            # accuracy is fitted to the baseline's FG% (ef, every shot) and 3P% (e3, threes only), NOT to points: volume is pinned to his shot count, accuracy to his percentages,
            # so points come out as FGA x FG% + threes + free throws, the way his real line was made. Positive = handicap. Steps are weighted by sample size.
            if ln['fga'] >= 1.5 and d['fga'] > 0:
                w = min(1.0, d['fga'] / 500.0); fe = d['fgm'] / d['fga'] - ln['fg'] / ln['fga']
                c['ef'] = clamp(c.get('ef', 0.0) + clamp(fe * .75 * w, -.015, .015), -.12, .14)
                if ln['tpa'] >= 1.0 and d['tpa'] > 0:
                    w3 = min(1.0, d['tpa'] / 250.0); e3 = d['tpm'] / d['tpa'] - ln['tp'] / ln['tpa']
                    c['e3'] = clamp(c.get('e3', 0.0) + clamp(e3 * .75 * w3, -.015, .015), -.10, .12)
            elif c.get('ug', 1) <= .06 and sim['pts'] - ln['pts'] > 1.0: c['ef'] = min(.09, c.get('ef', 0.0) + min(.012, (sim['pts'] - ln['pts']) * .0016))
        for a, t in L['teams'].items():
            if a in pace: t['pace_cal'] = clamp(t['pace_cal'] * (rp[a] / pace[a]) ** .9, .8, 1.25)
        for pid, c in cal.items(): L['players'][pid]['cal'] = {k: round(v, 3) for k, v in c.items()}
        pe = S.mean(abs(pace[a] - rp[a]) for a in pace) if pace else 0.0
        print('iter %d (%.0fs): MAE min %.2f pts %.2f reb %.2f ast %.2f tov %.2f | FGA %.2f 3PA %.2f FG%% %.1f 3P%% %.1f | team pace MAE %.2f (league sim %.1f real %.1f)' % (
            it + 1, time.time() - t0, S.mean(err['min']), S.mean(err['pts']), S.mean(err['reb']), S.mean(err['ast']), S.mean(err['tov']), S.mean(ev['fga']), S.mean(ev['tpa']), S.mean(ev['fg']), S.mean(ev['tp']), pe, S.mean(pace.values()) if pace else 0.0, (S.mean(rp[a] for a in pace) if pace else 0.0)), flush=True)
        json.dump(dict(players={pid: L['players'][pid]['cal'] for pid in cal}, pace={a: t['pace_cal'] for a, t in L['teams'].items()}), open(os.path.join(ROOT, 'data', 'cal.json'), 'w'))
        json.dump(L, open(os.path.join(ROOT, 'data', 'league.json'), 'w'))
if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6, int(sys.argv[2]) if len(sys.argv) > 2 else 1500)
