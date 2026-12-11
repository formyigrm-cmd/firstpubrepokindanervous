"""DailyDraft Props: PrizePicks-style slips on today's slate (player over/unders, first basket, game winners) paid from the DailyDraft wallet.
Lines and prices come from season-to-date logs blended with each player's baseline; everything settles from the real simulated games."""
import math, time
from .props import p_over, grade

EDGE = .93                                  # house keeps ~7 %: decimal odds = EDGE / probability
STATS = [('pts', 'Points'), ('reb', 'Rebounds'), ('ast', 'Assists'), ('tpm', '3-Pointers Made'), ('pra', 'Pts + Reb + Ast')]
VF = dict(pts=2.4, reb=1.35, ast=1.4, tpm=1.0, pra=2.6)       # default variance factors (var = mean * vf), fitted to the engine
IDX = dict(pts=5, reb=6, ast=7, tpm=14)
HOME_B, RATE_K = .30, .135                   # win probability = logistic(HOME_B + RATE_K * rating gap), fitted to simulated games
MAX_LEGS, MIN_STAKE, MAX_STAKE, MAX_MULT = 8, 100, 5000, 250


def gval(r, stat): return r[5] + r[6] + r[7] if stat == 'pra' else r[IDX[stat]]


def _prior(p):
    ln = p.get('line') or {}; mp = p.get('mpg') or p.get('tmin') or 20.0
    if ln:
        return dict(pts=ln.get('pts', 0), reb=ln.get('reb', 0), ast=ln.get('ast', 0), tpm=ln.get('tp', 0))
    o = p.get('ovr', 50); pos = p.get('pos', 'SF')
    return dict(pts=mp * max(.15, (o - 30) / 80.0), reb=mp * dict(PG=.07, SG=.08, SF=.12, PF=.2, C=.27).get(pos, .12), ast=mp * dict(PG=.17, SG=.1, SF=.08, PF=.07, C=.06).get(pos, .08), tpm=mp * .06)


def _model(S, pid, stat):
    """(mean, variance factor) for one player and stat."""
    p = S.L['players'][pid]; pr = _prior(p); prior = pr['pts'] + pr['reb'] + pr['ast'] if stat == 'pra' else pr[stat]
    rows = [r for r in S.glog.get(pid, []) if not r[19] and r[4] > 0]; n = len(rows); k = 10.0
    if n:
        vals = [gval(r, stat) for r in rows]; avg = sum(vals) / n
        mean = (n * avg + k * prior) / (n + k)
        vf_s = (sum((x - avg) ** 2 for x in vals) / max(1, n - 1)) / max(avg, .3)
        vf = (n * vf_s + 8 * VF[stat]) / (n + 8)
    else: mean, vf = prior, VF[stat]
    return mean, max(1.0, min(5.0, vf)), n


def team_rating(S, ab):
    ps = [S.L['players'][i] for i in S.L['teams'][ab]['players'] if S.out.get(i, 0) <= 0]
    ps = sorted(ps, key=lambda p: -(p.get('tmin') or 0))[:10]; w = [(p.get('tmin') or 1.0) for p in ps]
    return sum(p['ovr'] * x for p, x in zip(ps, w)) / max(1.0, sum(w))


def win_prob(S, h, a):
    d = team_rating(S, h) - team_rating(S, a)
    return 1.0 / (1.0 + math.exp(-(HOME_B + RATE_K * d)))


def dec(p, lo=1.12, hi=60.0): return round(min(hi, max(lo, EDGE / max(1e-6, p))), 2)


def _pre_board(S):
    """pregame prices for the games on S.day. Deterministic for a given day and state."""
    if S.phase != 'regular' or S.day >= len(S.sched): return None
    d = S.day; games = []; props = []; first = []
    for gi, (h, a) in enumerate(S.sched[d]):
        ph = win_prob(S, h, a)
        g = S.make_game(h, a, 0)
        games.append(dict(gi=gi, home=h, away=a, p_home=round(ph, 3), dec_home=dec(ph, 1.05), dec_away=dec(1 - ph, 1.05), rating_home=round(team_rating(S, h), 1), rating_away=round(team_rating(S, a), 1),
                          rec_home='%d-%d' % (S.rec[h]['w'], S.rec[h]['l']), rec_away='%d-%d' % (S.rec[a]['w'], S.rec[a]['l'])))
        # first basket: only starters are on the floor, shooters are weighted by shot volume
        st = [p for tm in (g.sides['A'], g.sides['H']) for p in tm.starters]
        w = {p.id: max(.5, (S.L['players'][p.id].get('tend') or {}).get('fga36', 12.0)) for p in st}; tot = sum(w.values())
        for p in st:
            pr = w[p.id] / tot
            first.append(dict(gi=gi, home=h, away=a, pid=p.id, name=p.name, team=(h if p in g.sides['H'].starters else a), pos=p.pos, p=round(pr, 3), dec=dec(pr, 2.0, 40.0)))
        for tm, opp, home in ((g.sides['H'], a, 1), (g.sides['A'], h, 0)):
            for p in sorted(tm.roster, key=lambda q: -(S.L['players'][q.id].get('tmin') or 0))[:7]:
                if S.out.get(p.id, 0) > 0 or (S.L['players'][p.id].get('tmin') or 0) < 18: continue
                for stat, label in STATS:
                    mean, vf, n = _model(S, p.id, stat)
                    if mean < (1.0 if stat == 'tpm' else 1.5): continue
                    best = None
                    for L in (math.floor(mean) - .5, math.floor(mean) + .5, math.floor(mean) + 1.5):
                        if L < .5: continue
                        po = min(.97, max(.03, p_over(0, mean, vf, L)))
                        if best is None or abs(po - .5) < abs(best[1] - .5): best = (L, po)
                    if not best: continue
                    L, po = best
                    props.append(dict(gi=gi, pid=p.id, name=p.name, team=tm.abbr, opp=opp, home=home, pos=p.pos, stat=stat, label=label, line=L, mean=round(mean, 1), n=n, p_over=round(po, 3), over=dec(po), under=dec(1 - po)))
    return dict(day=d, games=games, props=props, first=first)


_CACHE = {}
STAT_KEY = dict(pts='pts', reb='reb', ast='ast', tpm='tpm')


def _cur(g, pid, stat):
    for tm in g.sides.values():
        p = tm.players.get(pid)
        if p:
            st = g.pstat(p)
            return (st['pts'] + st['reb'] + st['ast']) if stat == 'pra' else st[STAT_KEY[stat]], p
    return None, None


def _live_props(S, g, gi, pre_props):
    """True Time: once a game tips, its player props become live lines: current total + what is still expected from the clock that is left."""
    el = S.elapsed(g); rem = max(0.0, 1.0 - el / 2880.0) if el < 1e8 else 0.0; out = []
    if rem <= .02: return out
    for x in pre_props:
        cur, p = _cur(g, x['pid'], x['stat'])
        if cur is None or p.out or p.dq: continue
        mean, vf, n = _model(S, x['pid'], x['stat']); m = mean * rem
        if m < .35: continue
        best = None
        for L in (math.floor(cur + m) - .5, math.floor(cur + m) + .5, math.floor(cur + m) + 1.5):
            if L < .5 or L < cur: continue
            po = min(.97, max(.03, p_over(cur, m, vf, L)))
            if best is None or abs(po - .5) < abs(best[1] - .5): best = (L, po)
        if not best: continue
        L, po = best
        out.append(dict(x, line=L, p_over=round(po, 3), over=dec(po), under=dec(1 - po), cur=cur, live=True, rem=round(rem, 3), mean=round(cur + m, 1), state='live'))
    return out


def board(S):
    """everything priced for the games on S.day; with True Time on, games that have tipped carry live lines and their winner / first-basket markets are locked."""
    if S.phase != 'regular' or S.day >= len(S.sched): return None
    k = (id(S), S.gid, S.day, len(S.out))
    if _CACHE.get('k') != k: _CACHE.clear(); _CACHE.update(k=k, b=_pre_board(S))
    bd = _CACHE['b']
    if not S.night: return bd
    props = []; games = []; st = S.game_states()
    for g in bd['games']:
        state = st.get('%s@%s' % (g['away'], g['home']), 'pre'); games.append(dict(g, state=state, locked=state != 'pre'))
    gstate = {x['gi']: x['state'] for x in games}
    for gi, game in enumerate(bd['games']):
        pre = [x for x in bd['props'] if x['gi'] == gi]; state = gstate[gi]
        if state == 'pre': props += [dict(x, live=False, state='pre') for x in pre]
        elif state == 'live': props += _live_props(S, S.night_game(game['home'], game['away']), gi, pre)
    return dict(bd, games=games, props=props, first=[dict(x, locked=gstate[x['gi']] != 'pre') for x in bd['first'] if gstate[x['gi']] == 'pre'])


class Slips:
    """slip book kept inside the DailyDraft object (so it saves with the wallet)."""

    @staticmethod
    def build(bd, legs):
        """validate client legs against the server's own board and return priced legs."""
        out = []; seen = set()
        if not isinstance(legs, list) or not legs: raise ValueError('Add at least one pick to your slip.')
        if len(legs) > MAX_LEGS: raise ValueError('A slip holds at most %d picks.' % MAX_LEGS)
        pidx = {(x['pid'], x['stat']): x for x in bd['props']}; gidx = {(g['home'], g['away']): g for g in bd['games']}; fidx = {(x['home'], x['away'], x['pid']): x for x in bd['first']}
        for lg in legs:
            t = lg.get('t')
            if t == 'prop':
                x = pidx.get((lg.get('pid'), lg.get('stat')))
                if not x or lg.get('side') not in ('over', 'under'): raise ValueError('That line is no longer on the board.')
                key = ('prop', x['pid'])
                if key in seen: raise ValueError('Only one stat per player on a slip (%s).' % x['name'])
                seen.add(key); out.append(dict(t='prop', pid=x['pid'], name=x['name'], team=x['team'], opp=x['opp'], stat=x['stat'], label=x['label'], line=x['line'], side=lg['side'], dec=x['over'] if lg['side'] == 'over' else x['under'], gi=x['gi']))
            elif t == 'win':
                g = gidx.get((lg.get('home'), lg.get('away')))
                if not g or lg.get('pick') not in (g['home'], g['away']): raise ValueError('That game is not on today\'s slate.')
                if g.get('locked'): raise ValueError('That game has already tipped off.')
                key = ('win', g['home'], g['away'])
                if key in seen: raise ValueError('Pick only one winner per game.')
                seen.add(key); out.append(dict(t='win', home=g['home'], away=g['away'], pick=lg['pick'], dec=g['dec_home'] if lg['pick'] == g['home'] else g['dec_away']))
            elif t == 'fb':
                x = fidx.get((lg.get('home'), lg.get('away'), lg.get('pid')))
                if not x: raise ValueError('That player is not in a starting lineup today.')
                key = ('fb', x['home'], x['away'])
                if key in seen: raise ValueError('Pick one first-basket scorer per game.')
                seen.add(key); out.append(dict(t='fb', home=x['home'], away=x['away'], pid=x['pid'], name=x['name'], team=x['team'], dec=x['dec']))
            else: raise ValueError('Unknown pick type.')
        return out

    @staticmethod
    def mult(legs):
        m = 1.0
        for l in legs:
            if l.get('res') not in ('void', 'push'): m *= l['dec']
        return round(min(MAX_MULT, m), 2)

    @staticmethod
    def settle(S, slip):
        """grade every leg from the finished games; returns True when the slip is settled."""
        d = slip['day']
        if S.day <= d and S.phase == 'regular': return False
        for l in slip['legs']:
            if l['t'] == 'prop':
                row = next((r for r in reversed(S.glog.get(l['pid'], [])) if r[0] == d and not r[19]), None)
                if not row or row[4] <= 0: l['res'] = 'void'; l['actual'] = None; continue
                v = gval(row, l['stat']); l['actual'] = v; r = grade(l['side'], l['line'], v, l['stat']); l['res'] = 'void' if r == 'push' else r
            elif l['t'] == 'win':
                g = next((x for x in S.log if x[0] == d and x[1] == l['home'] and x[2] == l['away']), None)
                if not g: l['res'] = 'void'; continue
                w = l['home'] if g[3] > g[4] else l['away']; l['actual'] = '%s %d-%d %s' % (l['away'], g[4], g[3], l['home']); l['res'] = 'win' if w == l['pick'] else 'lose'
            else:
                fb = S.first.get('%d|%s|%s|0' % (d, l['home'], l['away']))
                if not fb: l['res'] = 'void'; continue
                l['actual'] = S.L['players'].get(fb[0], {}).get('name', fb[0]); l['res'] = 'win' if fb[0] == l['pid'] else 'lose'
        live = [l for l in slip['legs'] if l['res'] != 'void']
        if any(l['res'] == 'lose' for l in live): slip['status'] = 'lost'; slip['payout'] = 0.0
        elif not live: slip['status'] = 'void'; slip['payout'] = float(slip['stake'])
        else: slip['status'] = 'won'; slip['payout'] = round(slip['stake'] * Slips.mult(slip['legs']), 2)
        slip['mult_final'] = Slips.mult(slip['legs'])
        return True
