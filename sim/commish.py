"""Commissioner Mode (GM Mode only): lockouts, suspensions, trading block and strategy for ANY team, spectate/sandbox, league-office powers."""
import random
from .gm import clamp, rebuild_rotation

ID_KEYS = dict(pace=(90, 108), three=(.15, .6), pnr=(0, .6), iso=(0, .4), post=(0, .3), dho=(0, .3), trans=(.3, 1.6), zone=(0, 1), help=(0, 1), dreb=(.7, 1.3), oreb=(.7, 1.3))
SCHEMES = ('drop', 'switch', 'hedge')
CFG_KEYS = dict(depth=(7, 12), starter_cap=(28, 42), timeout_eager=(0, 1))
MAX_LOCK_DAYS = 500
CUR_GAP = [None]           # (day, days) calendar offset for the active ctx, set by the server


def ensure(C):
    c = getattr(C, 'comm', None)
    if not isinstance(c, dict): c = C.comm = {}
    c.setdefault('lock', None); c.setdefault('spectate', False); c.setdefault('incidents', False); c.setdefault('log', [])
    return c


def note(C, msg):
    c = ensure(C); c['log'].append(dict(idx=C.idx, day=(C.S.day if C.S else None), msg=msg)); c['log'] = c['log'][-120:]; C.news('Commissioner: ' + msg)


def locked(C): return bool(ensure(C)['lock'])


def public(C):
    c = ensure(C); S = C.S
    susp = [dict(id=i, name=p['name'], team=p['team'], n=p['susp']['n'], why=p['susp']['why']) for i, p in C.L['players'].items() if p.get('susp')]
    blocks = [dict(id=i, name=p['name'], team=p['team'], ovr=p['ovr']) for i, p in C.L['players'].items() if p.get('cblock') or (p.get('block') and p.get('team'))]
    return dict(lock=c['lock'], spectate=c['spectate'], incidents=c['incidents'], log=c['log'][-40:][::-1], suspensions=susp, blocks=blocks, injuries=injury_catalog(), hurt=[dict(id=i, name=C.L['players'][i]['name'], team=C.L['players'][i]['team'], n=n) for i, n in sorted((S.out if S else {}).items(), key=lambda kv: -kv[1])[:40] if i in C.L['players']],
                can_lock=bool(C.phase == 'season' and S and S.phase == 'regular' and not c['lock'] and S.day < len(S.sched)),
                day=(S.day if S else None), days=(len(S.sched) if S else None), season_phase=(S.phase if S else None))


def set_gap(S):
    g = getattr(S, 'gap', None) if S else None; CUR_GAP[0] = tuple(g) if g else None


def shift(day):
    g = CUR_GAP[0]
    return day + (g[1] if g and day >= g[0] else 0)


# ------------------------------------------------------------------ lockout
def lock_start(C, reason='Owners and players have failed to agree on a new CBA.'):
    c = ensure(C); S = C.S
    if c['lock']: raise ValueError('The league is already locked out.')
    if C.phase != 'season' or not S or S.phase != 'regular' or S.day >= len(S.sched): raise ValueError('A lockout can only be called during the regular season.')
    S.finish_live(); S.finish_night()
    c['lock'] = dict(day=S.day, elapsed=0, reason=reason, rec={k: '%d-%d' % (v['w'], v['l']) for k, v in S.rec.items() if k == C.my})
    note(C, 'LOCKOUT. %s All games are suspended after day %d.' % (reason, S.day)); C.save()


def lock_advance(C, days, rng=None):
    c = ensure(C); lk = c['lock']; S = C.S
    if not lk: raise ValueError('There is no lockout.')
    days = int(clamp(int(days), 1, 120)); rng = rng or random.Random(C.seed + lk['elapsed'] + 17)
    if lk['elapsed'] + days > MAX_LOCK_DAYS: raise ValueError('Lockouts cannot run past %d days. End it.' % MAX_LOCK_DAYS)
    for _ in range(days):
        lk['elapsed'] += 1
        if lk['elapsed'] % 5 == 0:
            for pid in list(S.out):                     # nobody plays, bodies heal
                S.out[pid] -= 2
                if S.out[pid] <= 0: del S.out[pid]
        if lk['elapsed'] % 14 == 0:
            for p in C.L['players'].values():
                if p['team'] and p.get('mood') is not None and not rng.randrange(4): p['mood'] = clamp(p['mood'] - 2, 0, 100)
    for m in (30, 60, 90, 120, 180, 270, 365):
        if lk['elapsed'] - days < m <= lk['elapsed']: C.news('Lockout day %d: still no deal.' % lk['elapsed'])
    C.save(); return lk


def lock_end(C, mode):
    c = ensure(C); lk = c['lock']; S = C.S
    if not lk: raise ValueError('There is no lockout.')
    if mode == 'continue':
        S.gap = [S.day, int((getattr(S, 'gap', None) or [0, 0])[1] + lk['elapsed'])]
        msg = 'Lockout over after %d days. The season resumes on day %d with the same schedule.' % (lk['elapsed'], S.day)
    elif mode == 'playoffs':
        S.day = len(S.sched); S.gap = [S.day, int((getattr(S, 'gap', None) or [0, 0])[1] + lk['elapsed'])]
        S.advance(0)
        msg = 'Lockout over after %d days. The rest of the regular season is cancelled: the play-in begins from the standings as they stood.' % lk['elapsed']
    else: raise ValueError('Choose "continue" or "playoffs".')
    c['lock'] = None; note(C, msg); set_gap(S); C.save(); return msg


# ------------------------------------------------------------------ suspensions
def suspend(C, pid, n, why='Conduct detrimental to the league'):
    p = C.L['players'].get(pid)
    if not p or not p.get('team'): raise ValueError('Unknown player.')
    n = int(clamp(int(n), 1, 82)); p['susp'] = dict(n=n, why=why[:60])
    note(C, '%s (%s) suspended %d games: %s.' % (p['name'], p['team'], n, p['susp']['why'])); C.save()


def unsuspend(C, pid):
    p = C.L['players'].get(pid)
    if p and p.pop('susp', None): note(C, '%s reinstated by the commissioner.' % p['name']); C.save()


def tick_susp(C, teams):
    """called after games: one game served for every suspended player whose team played."""
    for p in C.L['players'].values():
        s = p.get('susp')
        if s and p['team'] in teams:
            s['n'] -= 1
            if s['n'] <= 0: p.pop('susp'); C.news('%s has served his suspension.' % p['name'])


def weekly(C, rng):
    """called once a week of regular play: optional random incidents, spectate upkeep"""
    c = ensure(C)
    if c['incidents'] and C.S and C.S.phase == 'regular' and rng.random() < .22:
        pool = [p for p in C.L['players'].values() if p.get('team') and not p.get('susp')]
        p = rng.choice(pool); why, n = rng.choice([('Leaving the bench during an altercation', 1), ('Flagrant foul review', 1), ('Violation of the anti-drug program', 5), ('Verbal altercation with a referee', 2), ('Unsportsmanlike conduct', 1)])
        suspend(C, p['id'], n, why)
    if c['spectate']:
        rebuild_rotation(C.L, C.my, keep_starters=False); C.cpu_fill(C.my)


# ------------------------------------------------------------------ trading block, any team
def team_block(C, pid, on):
    L = C.L; p = L['players'].get(pid)
    if not p or not p.get('team'): raise ValueError('Unknown player.')
    if on:
        p['cblock'] = True; p['dnp'] = 'block'
        if p['team'] == C.my: p['block'] = True
        note(C, '%s (%s) placed on the trading block.' % (p['name'], p['team']))
    else:
        for k in ('cblock', 'block'): p.pop(k, None)
        if p.get('dnp') == 'block': p.pop('dnp')
        note(C, '%s taken off the trading block.' % p['name'])
    C.save()


def blocked_pids(C): return [i for i, p in C.L['players'].items() if p.get('cblock') and p.get('team') and p['team'] != C.my]


def clear_moved(p):
    for k in ('cblock', 'block'): p.pop(k, None)
    if p.get('dnp') == 'block': p.pop('dnp')


def deadline_clear(C):
    ok, why, dl = __import__('sim.trade', fromlist=['x']).window(C)
    if ok or not C.S or C.S.phase == 'regular' and dl is not None and C.S.day < dl: return
    for p in C.L['players'].values():
        if p.get('cblock'): clear_moved(p)


# ------------------------------------------------------------------ strategy for any team
def team_view(C, ab):
    L = C.L; t = L['teams'][ab]
    pl = sorted((L['players'][i] for i in t['players']), key=lambda p: -p['ovr'])
    return dict(abbr=ab, name=t['name'], identity=t['identity'], coach_cfg=t['coach_cfg'], auto_rot=t.get('auto_rot', True), starters=t['starters'],
                ranges={k: list(v) for k, v in ID_KEYS.items()}, schemes=list(SCHEMES), cfg_ranges={k: list(v) for k, v in CFG_KEYS.items()},
                players=[dict(id=p['id'], name=p['name'], pos=p['pos'], ovr=p['ovr'], tmin=round(p.get('tmin') or 0, 1), susp=(p.get('susp') or {}).get('n', 0), cblock=bool(p.get('cblock') or p.get('block'))) for p in pl])


def team_set(C, ab, b):
    L = C.L; t = L['teams'][ab]
    for k, v in (b.get('identity') or {}).items():
        if k == 'scheme':
            if v in SCHEMES: t['identity']['scheme'] = v
        elif k in ID_KEYS: lo, hi = ID_KEYS[k]; t['identity'][k] = round(clamp(float(v), lo, hi), 3)
    for k, v in (b.get('coach_cfg') or {}).items():
        if k in CFG_KEYS: lo, hi = CFG_KEYS[k]; t['coach_cfg'][k] = type(t['coach_cfg'].get(k, lo))(clamp(float(v), lo, hi))
        elif k in ('hack', 'clutch_pull'): t['coach_cfg'][k] = bool(v)
    if b.get('starters') is not None or b.get('tmin') is not None or b.get('auto') is not None:
        me = C.my; C.my = ab
        try: C.set_lineup(b.get('starters'), b.get('tmin'), b.get('auto'))
        finally: C.my = me
    note(C, 'Reworked the %s game plan.' % t['name']); C.save()


# ------------------------------------------------------------------ misc powers
def injury_catalog():
    from .rotation import MINOR, MODERATE, SERIOUS
    return dict(minor=MINOR, moderate=MODERATE, serious=SERIOUS + ['torn labrum', 'broken wrist', 'stress fracture', 'torn patellar tendon', 'broken leg', 'concussion', 'torn hamstring', 'ruptured quad tendon'],
                presets=[['Day-to-day', 1], ['1 week', 4], ['2 weeks', 7], ['1 month', 14], ['2 months', 28], ['3 months', 40], ['6 months', 80], ['Season-ending', 82]])


def injure(C, pid, games, injury=None, severity=None):
    """sandbox injury: pick the injury and how long he is out. games <= 0 heals him."""
    p = C.L['players'].get(pid); S = C.S
    if not p or not p.get('team'): raise ValueError('Unknown player.')
    games = int(clamp(int(games), 0, 400))
    if games <= 0:
        S.out.pop(pid, None); p['status'] = 'active'; note(C, '%s healed.' % p['name']); C.save(); return
    inj = (str(injury or '').strip()[:40]) or 'undisclosed injury'
    sev = severity if severity in ('minor', 'moderate', 'serious') else ('minor' if games <= 2 else 'moderate' if games <= 24 else 'serious')
    S.out[pid] = games
    S.injlog.append(dict(day=S.day, po=(S.phase != 'regular'), pid=pid, name=p['name'], team=p['team'], injury=inj, severity=sev, games=games, by='commissioner'))
    note(C, '%s (%s) out %d game%s with a %s (%s).' % (p['name'], p['team'], games, '' if games == 1 else 's', inj, sev)); C.save()


def toggle(C, key, on):
    c = ensure(C)
    if key not in ('spectate', 'incidents'): raise ValueError('Unknown switch.')
    c[key] = bool(on)
    note(C, {'spectate': 'Spectator mode %s: your team is run by the AI.', 'incidents': 'Random league incidents %s.'}[key] % ('ON' if on else 'OFF')); C.save()


def force_trade(C, a, b, give, get):
    """commissioner fiat: any two teams swap players. No cap or valuation checks; roster sizes are patched by the AI afterwards."""
    L = C.L
    if a not in L['teams'] or b not in L['teams'] or a == b: raise ValueError('Pick two different teams.')
    if not give and not get: raise ValueError('Nobody to move.')
    for ids, src in ((give, a), (get, b)):
        for i in ids:
            if i not in L['teams'][src]['players']: raise ValueError('%s is not on that roster.' % (L['players'].get(i, {}).get('name', i)))
    for src, dst, ids in ((a, b, give), (b, a, get)):
        ts, td = L['teams'][src], L['teams'][dst]
        for pid in ids:
            p = L['players'][pid]; ts['players'].remove(pid)
            for k in ('starters', 'rotation'):
                if pid in ts[k]: ts[k].remove(pid)
            used = {L['players'][i]['num'] for i in td['players']}
            if p['num'] in used: p['num'] = next(str(n) for n in range(1, 100) if str(n) not in used)
            p['team'] = dst; td['players'].append(pid); clear_moved(p)
    for t in (a, b):
        rebuild_rotation(L, t, keep_starters=False)
        if t != C.my or ensure(C)['spectate']: C.cpu_fill(t); C.cpu_trim(t)
    g = ', '.join(L['players'][i]['name'] for i in give) or 'nothing'; r = ', '.join(L['players'][i]['name'] for i in get) or 'nothing'
    note(C, 'Ordered trade: %s send %s to %s for %s.' % (L['teams'][a]['name'], g, L['teams'][b]['name'], r)); C.save()
