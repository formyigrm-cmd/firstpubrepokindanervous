"""Player props: pregame lines from N simulated games on the SAME engine, live lines from current stats + remaining-minutes model."""
import math
from .engine import Game

STATS = ['pts', 'reb', 'ast', 'tpm', 'stl', 'blk', 'tov']
COMBOS = {'pr': ('pts', 'reb'), 'pa': ('pts', 'ast'), 'ra': ('reb', 'ast'), 'pra': ('pts', 'reb', 'ast'), 'sb': ('stl', 'blk')}
LABEL = dict(pts='Points', reb='Rebounds', ast='Assists', tpm='3-Pointers Made', stl='Steals', blk='Blocks', tov='Turnovers',
             pr='Pts+Reb', pa='Pts+Ast', ra='Reb+Ast', pra='Pts+Reb+Ast', sb='Stl+Blk', dd='Double-Double', td='Triple-Double')
VIG = 0.0225   # each side priced at fair p + 2.25% (≈4.5% hold)

def val(st, k):
    if k == 'reb': return st['orb'] + st['drb']
    if k == 'tpm': return st['tpm']
    if k in COMBOS: return sum(val(st, x) for x in COMBOS[k])
    return st[k]

def american(p):
    p = min(.96, max(.04, p))
    return int(round(-100 * p / (1 - p))) if p >= .5 else int(round(100 * (1 - p) / p))

def nb_pmf(mean, vf, n):
    """pmf 0..n of NB with given mean and variance factor (var = mean*vf); Poisson when vf<=1.02."""
    if mean <= 1e-9: return [1.0] + [0.0] * n
    out = []
    if vf <= 1.02:
        p = math.exp(-mean); out.append(p)
        for k in range(1, n + 1): p *= mean / k; out.append(p)
        return out
    r = mean / (vf - 1.0); q = r / (r + mean)
    p = q ** r; out.append(p)
    for k in range(1, n + 1): p *= (k - 1 + r) / k * (1 - q); out.append(p)
    return out

def p_over(cur, mean, vf, line):
    """P(cur + R > line) with R ~ NB(mean, vf)."""
    need = int(math.floor(line - cur)) + 1      # R must be >= need
    if need <= 0: return 1.0
    n = need + 1
    pm = nb_pmf(mean, vf, n + int(mean * 4 + 25))
    return max(0.0, 1.0 - sum(pm[:need]))

class PropBook:
    def __init__(self, league, home, away, n=160, seed=7, lineups=None, opts=None):
        self.league = league; self.home = home; self.away = away
        self.sim = {}   # pid -> dict(stat -> list)
        self.base = {}
        mins = {}
        for i in range(n):
            g = Game(league, home, away, seed=seed * 100003 + i, opts=opts, lineups=lineups); g.sim_all()
            for tm in g.sides.values():
                for p in tm.roster:
                    st = dict(p.st); st['min'] = p.sec / 60.0
                    d = self.sim.setdefault(p.id, {'_n': 0, '_team': tm.abbr, '_name': p.name, '_pos': p.pos})
                    d['_n'] += 1
                    for k in STATS + list(COMBOS): d.setdefault(k, []).append(val(st, k))
                    d.setdefault('min', []).append(st['min'])
                    d.setdefault('dd', []).append(1 if sum(1 for k in ('pts', 'reb', 'ast', 'stl', 'blk') if val(st, k) >= 10) >= 2 else 0)
                    d.setdefault('td', []).append(1 if sum(1 for k in ('pts', 'reb', 'ast', 'stl', 'blk') if val(st, k) >= 10) >= 3 else 0)
        self.n = n
        for pid, d in self.sim.items():
            m = sum(d['min']) / n
            self.base[pid] = {'min': m, '_team': d['_team'], '_name': d['_name'], '_pos': d['_pos']}
            for k in STATS + list(COMBOS):
                mean = sum(d[k]) / n; var = sum((x - mean) ** 2 for x in d[k]) / max(1, n - 1)
                self.base[pid][k] = dict(mean=mean, vf=max(1.0, var / mean) if mean > .05 else 1.0, pm=mean / max(m, 1.0))
            self.base[pid]['dd'] = sum(d['dd']) / n; self.base[pid]['td'] = sum(d['td']) / n

    # ------------------------------------------------------------------ pregame
    def pregame(self, min_min=9.0):
        rows = []
        for pid, b in self.base.items():
            if b['min'] < min_min: continue
            r = dict(pid=pid, name=b['_name'], team=b['_team'], pos=b['_pos'], min=round(b['min'], 1), props=[])
            for k in STATS + list(COMBOS):
                mean = b[k]['mean']
                if mean < .45 and k in ('stl', 'blk', 'tpm', 'sb'): 
                    pass
                vals = sorted(self.sim[pid][k]); n = len(vals)
                line = vals[n // 2] - .5 if vals[n // 2] > 0 else .5   # median-ish, half-point
                # choose the half-point line that makes over closest to 50%
                cands = [math.floor(mean) - .5, math.floor(mean) + .5, math.floor(mean) + 1.5]
                best = None
                for L in cands:
                    if L < .5: continue
                    po = sum(1 for x in vals if x > L) / n
                    if best is None or abs(po - .5) < abs(best[1] - .5): best = (L, po)
                if best is None: best = (.5, sum(1 for x in vals if x > .5) / n)
                L, po = best; po = min(.97, max(.03, po))
                r['props'].append(dict(stat=k, label=LABEL[k], line=L, mean=round(mean, 2), p_over=round(po, 3), **self.prices(po)))
            for k in ('dd', 'td'):
                p = b[k]
                if p >= .03 or k == 'dd' and b['min'] > 24:
                    r['props'].append(dict(stat=k, label=LABEL[k], line=None, mean=None, p_over=round(p, 3), **self.prices(p)))
            rows.append(r)
        rows.sort(key=lambda r: -r['min'])
        return rows

    @staticmethod
    def prices(po):
        return dict(over=american(po + VIG), under=american(1 - po + VIG), p_over_fair=round(po, 3))

    # ------------------------------------------------------------------ live
    def live(self, g, pid, stat, line=None):
        """live line + prices for one player/stat from the game state."""
        tm = next(t for t in g.sides.values() if pid in t.players); p = tm.players[pid]; b = self.base.get(pid)
        st = dict(p.st)
        if not b: return None
        elapsed = self.elapsed(g); total = 2880.0 + max(0, g.q - 4) * 300.0
        rem_frac = max(0.0, 1 - elapsed / 2880.0) if g.q <= 4 else 0.0
        if g.over: rem_min = 0.0
        else:
            exp_min = b['min'] * rem_frac if not (p.dq or p.out) else 0.0
            if g.q > 4: exp_min = b['min'] * .12
            # players on the floor now with a depressed bench share: slight tilt
            rem_min = exp_min
        def rem(k):
            if k in COMBOS: return sum(rem(x) for x in COMBOS[k]), sum(rem(x) * 0 for x in COMBOS[k])
            c = b[k]; return c['pm'] * rem_min, c['vf']
        if stat in ('dd', 'td'):
            ps = []
            for k in ('pts', 'reb', 'ast', 'stl', 'blk'):
                m, vf = rem(k); ps.append(p_over(val(st, k), m, vf, 9.5))
            need = 2 if stat == 'dd' else 3
            dp = [1.0] + [0.0] * 5
            for pk in ps:
                nd = [0.0] * 6
                for i, x in enumerate(dp):
                    nd[i] += x * (1 - pk); 
                    if i + 1 <= 5: nd[i + 1] += x * pk
                dp = nd
            po = sum(dp[need:])
            return dict(stat=stat, label=LABEL[stat], line=None, cur=None, p_over=round(po, 4), **self.prices(po))
        if stat in COMBOS:
            ks = COMBOS[stat]; m = sum(b[k]['pm'] for k in ks) * rem_min; vf = sum(b[k]['vf'] * b[k]['mean'] for k in ks) / max(.1, sum(b[k]['mean'] for k in ks))
        else: m = b[stat]['pm'] * rem_min; vf = b[stat]['vf']
        cur = val(st, stat)
        if line is None:
            line = math.floor(cur + m) + .5 if abs(math.floor(cur + m) + .5 - (cur + m)) <= .5 else math.floor(cur + m) - .5
            line = max(line, cur + .5 if g.over else line)
            line = max(.5, line)
        po = p_over(cur, m, vf, line)
        return dict(stat=stat, label=LABEL[stat], line=line, cur=cur, proj=round(cur + m, 2), p_over=round(po, 4), **self.prices(po))

    @staticmethod
    def elapsed(g):
        if g.q <= 4: return (g.q - 1) * 720.0 + (720.0 - g.clock)
        return 2880.0

    def live_board(self, g, pids=None):
        out = []
        for pid, b in self.base.items():
            tm = next(t for t in g.sides.values() if pid in t.players); p = tm.players[pid]
            if pids is not None and pid not in pids: continue
            if b['min'] < 9 and not p.on: continue
            row = dict(pid=pid, name=b['_name'], team=b['_team'], on=p.on, out=bool(p.out or p.dq), props=[])
            for k in STATS + list(COMBOS) + ['dd', 'td']:
                r = self.live(g, pid, k)
                if r: row['props'].append(r)
            out.append(row)
        out.sort(key=lambda r: -self.base[r['pid']]['min'])
        return out

def grade(side, line, final, stat):
    if stat in ('dd', 'td'): hit = bool(final)
    else: hit = final > line
    if stat in ('dd', 'td'): return 'win' if (side == 'over') == hit else 'lose'
    if final == line: return 'push'
    return 'win' if (side == 'over') == hit else 'lose'

def payout(stake, american_odds):
    return stake * (american_odds / 100.0 if american_odds > 0 else 100.0 / -american_odds)
