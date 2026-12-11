"""GM Mode usage system.

Every player carries an accustomed shot volume (FGA per 36) taken from what he actually averaged last season / on his last team,
never from his ratings.  In a game the engine's emergent play-calling is steered so each player's real shot count follows his target:

  * AUTO   target = his past FGA/36 (scaled so the team still takes a realistic number of shots in total).
  * MANUAL you name Option 1 / 2 / 3.  Those three slots carry the volume of the team's three biggest auto shooters, so moving a role
           player to Option 1 gives him a first option's shots and takes them from the man you moved down.
  * ROLE COMFORT  a player asked to shoot more than he is used to loses accuracy and turns it over more, in proportion to the jump.
           Each game played in the role moves his accustomed volume toward the target, so the penalty fades (about 25-30 games).
  * WEAK SUPPORTING CAST  the best shooters on a thin roster take extra shots (their stats inflate) and pay the same comfort price.
"""
import json, os
from .model import clamp

_RHO = None


def rho(p):
    """The engine does not reproduce a baseline line's shooting efficiency exactly, so a man's natural engine volume differs from his
    baseline FGA.  data/usage_cal.json (tools_usage_cal.py) holds engine FGA / baseline FGA per player; targets built from a baseline
    line are expressed in engine volume so his points stay on his baseline.  Players with no entry (drafted, generated) use 1.0."""
    global _RHO
    if _RHO is None:
        try: _RHO = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'usage_cal.json'))).get('rho', {})
        except Exception: _RHO = {}
    return 1.0          # the engine is now calibrated to each man's baseline shot count (ug), so targets are real shots; the old per-player multiplier (up to 6x) is retired

BUDGET = 87.0          # team field-goal attempts per game at league-average pace
NOMINAL = 1.6          # engine shot weight -> real FGA/36 (only for players with no past stats at all)
K_PRIOR = 3.5          # controller: how many "virtual shots" of inertia it starts with
PEN = .09              # accuracy lost per +100% usage jump
PEN_MAX = .05
DRIFT = .055           # share of the gap closed per full game in the role


def past_fga36(p):
    """FGA per 36 from his last real season (career log), else the baseline line (his previous team), else a tendency guess."""
    for row in reversed(p.get('hist') or []):
        gp, mp = row[2] or 0, row[3] or 0
        if gp < 8 or mp < 8: continue
        fga = row[19] if len(row) > 19 and row[19] else None
        if fga is None and row[14]: fga = row[4] / (2.238 * row[14] / 100.0)      # points / (2 * TS * 1.119) when only old saves exist
        if fga: return fga / mp * 36.0, '%s %s' % (row[1] or '', row[0])
    ln = p.get('line') or {}
    if ln.get('fga') and p.get('mpg'): return ln['fga'] / p['mpg'] * 36.0 * rho(p), 'last season'
    t = p.get('tend') or {}
    return (t.get('fga36', 12.0) * ((p.get('cal') or {}).get('ug', 1.0)) * NOMINAL), 'tendencies'


def past_ast36(p):
    for row in reversed(p.get('hist') or []):
        gp, mp = row[2] or 0, row[3] or 0
        if gp >= 8 and mp >= 8 and row[6] is not None: return row[6] / mp * 36.0
    ln = p.get('line') or {}
    if ln.get('ast') is not None and p.get('mpg'): return ln['ast'] / p['mpg'] * 36.0
    return None


def ensure(p):
    """p['usg'] = {b: auto target (past FGA/36), u: accustomed volume that drifts with the role, src, nh}."""
    nh = len(p.get('hist') or [])
    u = p.get('usg')
    if not u:
        b, src = past_fga36(p); u = p['usg'] = dict(b=round(clamp(b, 2.0, 32.0), 2), u=round(clamp(b, 2.0, 32.0), 2), src=src, nh=nh, a=past_ast36(p))
    elif u.get('nh') != nh:                      # a new season was logged: his past team is now the one he just played for
        b, src = past_fga36(p); u['b'] = round(clamp(b, 2.0, 32.0), 2); u['src'] = src; u['nh'] = nh; u['a'] = past_ast36(p)
    return u


def healthy_budget(L, ab):
    """shots a team takes when everyone is healthy: its own rotation's baseline volume over 240 minutes (their real pace and shot diet, not a league constant)."""
    rows = sorted((L['players'][i] for i in L['teams'][ab]['players']), key=lambda q: -(q.get('mpg') or q.get('tmin') or 0))
    left = 240.0; tot = 0.0
    for q in rows:
        m = min(left, q.get('mpg') or q.get('tmin') or 0.0)
        if m <= 0: break
        tot += ensure(q)['b'] * m / 36.0; left -= m
        if left <= 0: break
    return tot if tot > 60 else BUDGET


def top5(L, ab):
    ps = sorted((L['players'][i] for i in L['teams'][ab]['players'] if not str(L['players'][i].get('status', '')).startswith('out')), key=lambda q: -(q.get('tmin') or 0))[:5]
    return sum(q['ovr'] for q in ps) / max(1, len(ps))


def plan(L, ab, players):
    """targets for one team. players: list of dicts {id, tmin, d}. Returns {pid: dict(tgt, usual, base, opt, excess)} and the auto top-3."""
    ps = [p for p in players if p['tmin'] > .5]
    if not ps: return {}, []
    ug = {p['id']: ensure(p['d']) for p in ps}
    base = {p['id']: ug[p['id']]['b'] for p in ps}
    order = sorted(ps, key=lambda p: -(base[p['id']] * p['tmin']))   # who shoots the most per game
    auto3 = [p['id'] for p in order[:3]]
    vals = sorted((base[i] for i in auto3), reverse=True)
    spec = (L['teams'][ab].get('usage') or {})
    opts = [i for i in (spec.get('opts') or []) if i in base][:3] if spec.get('mode') == 'manual' else []
    manual = bool(opts)
    tgt = dict(base)
    if manual:
        cap = (vals[-1] if vals else 12.0) * .8
        for i in tgt:
            if i not in opts: tgt[i] = min(tgt[i], cap)              # a man who is not an option stops being a volume shooter
        for k, i in enumerate(opts): tgt[i] = vals[min(k, len(vals) - 1)]
        sel = list(opts)
    else: sel = list(auto3)
    # a thin supporting cast pushes the volume onto its best shooters
    allt = [top5(L, t) for t in L['teams']]; lg = sum(allt) / len(allt); gap = clamp((lg - top5(L, ab)) / 10.0, 0.0, .6)
    for i in sel: tgt[i] *= 1 + .16 * gap
    B = healthy_budget(L, ab)
    sm = sum(p['tmin'] for p in ps) or 1.0
    tm = {p['id']: p['tmin'] * 240.0 / sm for p in ps}          # minutes as shares of a 240-minute game
    tot = sum(tgt[i] * tm[i] / 36.0 for i in tgt)
    Bhi = B * 1.04
    if tot > Bhi:                                                      # too many shooters: everyone outside the options gives shots back
        B = Bhi
        rest = sum(tgt[i] * tm[i] / 36.0 for i in tgt if i not in sel); fixed = tot - rest
        s = clamp((B - fixed) / rest, .5, 1.0) if rest > 0 else 1.0
        for i in tgt:
            if i not in sel: tgt[i] *= s
        tot = sum(tgt[i] * tm[i] / 36.0 for i in tgt)
        if tot > B:
            for i in tgt: tgt[i] *= B / tot
    elif tot < B * .93 and sel:                                       # a real shooter is missing: his shots go to the options (inflated volume, rushed efficiency)
        deficit = B - tot; w = sum(tgt[i] * tm[i] / 36.0 for i in sel)
        f = clamp(1 + deficit / max(w, 1e-6), 1.0, 1.2)
        for i in sel: tgt[i] *= f
    out = {}
    for p in ps:
        i = p['id']; u = ug[i]; ex = max(0.0, tgt[i] / max(u['u'], 2.0) - 1.0)
        out[i] = dict(tgt=tgt[i], usual=u['u'], base=u['b'], opt=(sel.index(i) + 1 if i in sel else 0), excess=ex)
    return out, auto3


def prepare(L, tm):
    """called by the engine after lineups are set; tm is a model.TeamState."""
    for p in tm.roster: p.tgt36 = None; p.atgt = None; p.comf = 0.0; p.fga_base = p.fga36; p.ugc = 1.0; p.ag_base = p.ag
    rows = [dict(id=p.id, tmin=p.tmin, d=p.d) for p in tm.roster if not p.out]
    if not rows: return
    pl, _ = plan(L, tm.abbr, rows)
    for p in tm.roster:
        r = pl.get(p.id)
        if not r: continue
        p.tgt36 = r['tgt']; p.atgt = (p.d.get('usg') or {}).get('a'); p.comf = clamp(PEN * r['excess'], 0.0, PEN_MAX); p.ugc = clamp(p.d.get('ugc', 1.0), .4, 3.0)
        if r['excess'] > 0: p.tv *= 1 + .6 * min(r['excess'], .6)
        p.fga36 = p.fga_base * p.ugc


def tick(tm):
    """called once per possession for the team with the ball: steer each player's shot weight toward his real-volume target."""
    for p in tm.on:
        if p.tgt36 is None: continue
        exp = p.tgt36 * p.sec / 2160.0; act = p.st['fga']
        rr = (exp + K_PRIOR) / (act + K_PRIOR)
        af = 1.0
        if p.atgt is not None:                                       # assists follow what he averaged before, whoever his teammates are
            ae = p.atgt * p.sec / 2160.0; aa = p.st['ast']; af = clamp(((ae + 1.5) / (aa + 1.5)) ** 2.0, .01, 6.0)
        p.ag = af * p.ag_base * (clamp(1.0 / rr, .06, 1.0) ** .9 if rr > 1 else 1.0)      # a man who is behind on shots passes less until he has had his touches
        p.fga36 = p.fga_base * p.ugc * clamp(((exp + K_PRIOR) / (act + K_PRIOR)) ** 2.2, .3, 8.0)


def after_game(g):
    """learn from the game: the weight correction carries into the next game, and the player gets more used to his volume."""
    for tm in g.sides.values():
        for p in tm.roster:
            if p.tgt36 is None or p.sec < 480: continue
            real = p.st['fga'] * 2160.0 / p.sec
            d = p.d; d['ugc'] = round(clamp(d.get('ugc', 1.0) * (p.tgt36 / max(real, 1.0)) ** .45, .4, 3.0), 3)
            u = d.get('usg')
            if u: u['u'] = round(u['u'] + (p.tgt36 - u['u']) * DRIFT * clamp(p.sec / 1800.0, .2, 1.4), 3)


def view(L, ab):
    """for the Strategy screen: every player's auto volume, current role, adaptation and expected FGA per game."""
    t = L['teams'][ab]
    rows = [dict(id=i, tmin=L['players'][i].get('tmin') or 0.0, d=L['players'][i]) for i in t['players'] if not str(L['players'][i].get('status', '')).startswith('out')]
    pl, auto3 = plan(L, ab, rows)
    spec = t.get('usage') or {}
    out = []
    for i in t['players']:
        p = L['players'][i]; r = pl.get(i); u = ensure(p)
        row = dict(id=i, name=p['name'], pos=p['pos'], ovr=p['ovr'], tmin=round(p.get('tmin') or 0, 1), base=u['b'], usual=round(u['u'], 1), src=u['src'])
        if r:
            row.update(tgt=round(r['tgt'], 1), opt=r['opt'], fga=round(r['tgt'] * row['tmin'] / 36.0, 1), adapt=int(round(100 * clamp(1 - r['excess'] * 2.0, 0, 1))) if r['excess'] > 0 else 100, jump=round(100 * r['excess']))
        out.append(row)
    out.sort(key=lambda r: -(r.get('fga') or 0))
    return dict(mode=spec.get('mode', 'auto'), opts=[i for i in (spec.get('opts') or []) if i in t['players']], auto=auto3, players=out)
